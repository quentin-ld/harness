"""Integrity tests for the declared sources.

These are the tests that keep the generator honest: a template that does not
exist, a token nobody provides, or two sources claiming the same destination
all produce a *quiet* wrong result at sync time. Here they are loud.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness import render as R
from harness import inspect
from harness.project import Project
from harness.registry import DEFAULT_SITE, load_projects
from harness.site import SITE_AGENTS_BLOCK, site_facts, site_sources
from harness.skilldoc import SkillDoc
from harness.sources import (
    ALL,
    BLOCK,
    CLASSES,
    LINES,
    MERGE,
    OWNED,
    SEED,
    SKILL_FILENAME,
    SOURCES,
    SOURCES_DIR,
    SourceFile,
    by_class,
    fleet_skills,
    for_project,
    skill_of,
)

PLUGIN_FIXTURE = """<?php
/**
 * Plugin Name: Fixture
 * Requires PHP: 8.1
 * Requires at least: 6.2
 * Text Domain: fixture
 */
"""

THEME_FIXTURE = """/*
Theme Name: Fixture
Text Domain: fixture
*/
"""

EXECUTABLE = (
    "bin/harness",
    ".githooks/pre-commit",
    ".githooks/pre-push",
    ".githooks/pre-release",
)


def destination_collisions(sources) -> set[str]:
    """Destinations two sources disagree about.

    One pair is allowed, and it is ordered rather than ambiguous: a README with
    no managed region at all has no onboarding, so it is seeded once with a
    skeleton and the marked region inside it is kept current from then on. The
    order is the contract, because the block fills the empty markers the
    skeleton leaves behind, so callers check that separately. Any other pair on
    one destination is two sources disagreeing about one file.
    """
    by_dest: dict[str, list[str]] = {}
    for source in sources:
        by_dest.setdefault(source.dest, []).append(source.klass)
    return {
        dest
        for dest, classes in by_dest.items()
        if len(classes) > 1 and set(classes) != {SEED, BLOCK}
    }


class FixtureMixin(unittest.TestCase):
    """Builds throwaway projects, disposed of by the test runner."""

    def make_project(self, kind: str) -> Project:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)

        root = Path(tmp.name)
        (root / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        if kind == "plugin":
            path = root / "wp-content/plugins/fixture"
            path.mkdir(parents=True)
            (path / "fixture.php").write_text(PLUGIN_FIXTURE, encoding="utf-8")
        else:
            path = root / "wp-content/themes/fixture"
            path.mkdir(parents=True)
            (path / "style.css").write_text(THEME_FIXTURE, encoding="utf-8")
        return Project.load(path)


class SourceIntegrityTest(FixtureMixin):
    def test_sources_are_declared(self) -> None:
        self.assertTrue(SOURCES, "the generator would produce nothing")

    def test_every_declared_class_is_implemented(self) -> None:
        for source in SOURCES:
            self.assertIn(source.klass, CLASSES, source.dest)

    def test_every_template_exists(self) -> None:
        # A missing template used to surface only at sync time, per project.
        # It belongs here, where it fails once and names the file.
        for source in SOURCES:
            path = SOURCES_DIR / source.src
            self.assertTrue(path.is_file(), f"missing template: {source.src}")

    def test_every_template_renders_for_a_plugin(self) -> None:
        facts = self.make_project("plugin").facts("0.0.0")
        for source in SOURCES:
            with self.subTest(source=source.src):
                R.render_tokens(
                    (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
                )

    def test_every_template_renders_for_a_theme(self) -> None:
        facts = self.make_project("theme").facts("0.0.0")
        for source in SOURCES:
            with self.subTest(source=source.src):
                R.render_tokens(
                    (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
                )

    def test_templates_leave_no_unrendered_placeholder(self) -> None:
        # Catches a token written in lowercase, which render_tokens ignores by
        # design and which would otherwise ship verbatim into every project.
        facts = self.make_project("plugin").facts("0.0.0")
        for source in SOURCES:
            rendered = R.render_tokens(
                (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
            )
            with self.subTest(source=source.src):
                self.assertNotIn("{{", rendered)

    def test_no_two_sources_target_the_same_destination_for_one_kind(self) -> None:
        for kind in ("plugin", "theme"):
            sources = for_project(self.make_project(kind))
            with self.subTest(kind=kind):
                self.assertEqual(destination_collisions(sources), set())

            # Order is the contract, not just membership: the skeleton is
            # written before the block that fills the markers it leaves empty.
            seeded = [s.klass for s in sources if s.dest == "README.md"]
            if seeded:
                self.assertLess(
                    seeded.index(SEED),
                    seeded.index(BLOCK),
                    "the skeleton must be written before the block that fills it",
                )

    def test_executable_sources_declare_an_executable_mode(self) -> None:
        declared = {source.dest: source for source in SOURCES}
        for dest in EXECUTABLE:
            self.assertIn(dest, declared, dest)
            mode = declared[dest].mode
            self.assertIsNotNone(mode, dest)
            self.assertTrue(mode & 0o111, dest)

    def test_scopes_are_known(self) -> None:
        for source in SOURCES:
            for kind in source.scope:
                self.assertIn(kind, (ALL, "plugin", "theme"), source.dest)

    def test_no_source_template_carries_an_execute_bit(self) -> None:
        """B4 — the two files called `bin/harness`, told apart by their mode.

        `sources/common/runtime/bin__harness` is a template: `sync` renders it
        into every project as that project's `bin/harness`, and gives the
        rendered copy its mode from `SourceFile.mode`. An execute bit on the
        template is a second declaration of a fact the source already carries, in
        a place no project can see -- and it is the shape the name confusion
        takes in file form, because the file that *is* called `bin/harness` in
        this checkout is the launcher, which is a different program.

        Measured before writing it:
        `chmod +x sources/common/runtime/bin__harness` left the suite green, 579
        tests.
        """
        offenders = sorted(
            str(path.relative_to(SOURCES_DIR))
            for path in SOURCES_DIR.rglob("*")
            if path.is_file() and path.stat().st_mode & 0o111
        )
        self.assertEqual(
            offenders,
            [],
            "templates under sources/ are rendered, and the rendered file's mode "
            "comes from SourceFile.mode; an execute bit here says nothing about "
            "any project, and on bin__harness it is how the runtime gets mistaken "
            "for the launcher of the same name",
        )

    def test_merge_templates_are_json_objects(self) -> None:
        for source in by_class(MERGE):
            data = json.loads((SOURCES_DIR / source.src).read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict, source.src)

    def test_block_templates_carry_no_markers_of_their_own(self) -> None:
        # The engine adds the markers. A template carrying its own would make
        # the block ambiguous on the second sync.
        for source in by_class(BLOCK):
            text = (SOURCES_DIR / source.src).read_text(encoding="utf-8")
            self.assertNotIn(R.BLOCK_START, text, source.src)
            self.assertNotIn(R.BLOCK_END, text, source.src)

    def test_owned_shell_templates_start_with_a_shebang(self) -> None:
        for source in by_class(OWNED):
            if not source.dest.endswith((".sh", "/harness")):
                continue
            text = (SOURCES_DIR / source.src).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("#!"), source.src)

    def test_line_lists_declare_no_duplicate(self) -> None:
        # `_apply_lines` appends every occurrence of a *missing* line rather
        # than a deduplicated set, so a line declared twice in a template ships
        # twice into every project that receives it. `.harness` was declared
        # twice and eight themes carried it twice; S10 forbids the duplicate.
        for source in by_class(LINES):
            seen: set[str] = set()
            for line in (SOURCES_DIR / source.src).read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                self.assertNotIn(
                    stripped,
                    seen,
                    f"{source.src} declares {stripped!r} twice",
                )
                seen.add(stripped)

    def test_all_scope_matches_every_kind(self) -> None:
        source = SourceFile(klass=OWNED, src="x", dest="y", scope=frozenset({ALL}))
        for kind in ("plugin", "theme"):
            self.assertTrue(source.applies_to(self.make_project(kind)))

    def test_plugin_scope_excludes_themes(self) -> None:
        source = SourceFile(
            klass=OWNED, src="x", dest="y", scope=frozenset({"plugin"})
        )
        self.assertTrue(source.applies_to(self.make_project("plugin")))
        self.assertFalse(source.applies_to(self.make_project("theme")))


class PluginThemeSplitTest(FixtureMixin):
    """A plugin carries a test layer; a theme does not (ADR 0009).

    The decision is a shape, so it is asserted both ways: what a theme no
    longer receives, and what it still does.
    """

    def _sources(self, dest: str) -> list[SourceFile]:
        return [source for source in SOURCES if source.dest == dest]

    def test_the_two_theme_scaffolds_are_declared_for_no_kind(self) -> None:
        # Stage 4 added these for themes and stage 5 removes them. A removed
        # source is asserted rather than assumed: the only other way to know
        # is to grep the declaration list.
        destinations = {source.dest for source in SOURCES}
        self.assertNotIn("tests/bootstrap.php", destinations)
        self.assertNotIn(".config/phpunit.integration.xml.dist", destinations)

    def test_a_theme_receives_neither_scaffold(self) -> None:
        destinations = {
            source.dest for source in for_project(self.make_project("theme"))
        }
        self.assertNotIn("tests/bootstrap.php", destinations)
        self.assertNotIn(".config/phpunit.integration.xml.dist", destinations)

    def test_install_wp_tests_is_plugin_only(self) -> None:
        # The installer serves an integration suite, and a theme has none.
        (source,) = self._sources("bin/install-wp-tests.sh")
        self.assertEqual(source.scope, frozenset({"plugin"}))
        self.assertFalse(
            source.applies_to(self.make_project("theme")),
            "a theme must not receive the WordPress test installer",
        )

    def test_infection_is_plugin_only(self) -> None:
        # Its condition was `bool(project.phpunit_dir)`, which a theme stops
        # satisfying once the config is gone; the scope states the decision on
        # top of it so the intent survives a change to the detector.
        (source,) = self._sources("infection.json5")
        self.assertEqual(source.scope, frozenset({"plugin"}))

    def test_each_merge_has_one_variant_per_kind(self) -> None:
        for dest in ("composer.json", "package.json"):
            scopes = {
                kind for source in self._sources(dest) for kind in source.scope
            }
            with self.subTest(dest=dest):
                self.assertEqual(scopes, {"plugin", "theme"})

    def test_a_theme_still_receives_the_lint_and_the_skills(self) -> None:
        # The other half of the decision: a theme keeps everything except the
        # test layer, so the sources that carry the gates must still apply.
        destinations = {
            source.dest for source in for_project(self.make_project("theme"))
        }
        for dest in (
            "bin/harness",
            ".config/phpcs.xml",
            ".config/phpcs-project.xml",
            ".githooks/pre-commit",
            ".githooks/pre-push",
            ".githooks/pre-release",
            "AGENTS.md",
            ".distignore",
        ):
            with self.subTest(dest=dest):
                self.assertIn(dest, destinations)
        skills = {Path(s.dest).parent.name for s in for_project(self.make_project("theme"))}
        self.assertIn("mutation-testing", skills)


class ReadmeCompatSourceTest(FixtureMixin):
    """The README's second managed region: version, floors, licence.

    Its facts come from the header, so what a README announces cannot diverge
    from the code. It is named because it shares `README.md` with the
    development region, and the default region may not change shape — its
    markers are already committed in every project.
    """

    def compat(self) -> SourceFile:
        matches = [source for source in SOURCES if source.region == "compat"]
        self.assertEqual(len(matches), 1, "expected exactly one compat source")
        return matches[0]

    def test_it_is_a_named_block_on_the_readme(self) -> None:
        source = self.compat()
        self.assertEqual(source.klass, BLOCK)
        self.assertEqual(source.dest, "README.md")
        self.assertEqual(source.region, "compat")
        self.assertEqual(source.scope, frozenset({ALL}))
        self.assertFalse(source.from_project)

    def test_the_default_region_keeps_its_name_unset(self) -> None:
        default = [
            source
            for source in SOURCES
            if source.dest == "README.md" and source.src.endswith("README.harness.md")
        ]
        self.assertEqual(len(default), 1)
        self.assertIsNone(default[0].region)

    def test_the_readme_carries_the_seed_and_two_regions_in_order(self) -> None:
        # Order is the contract: the skeleton is seeded first, then each region
        # is filled, and the default region is filled before the named one.
        classes = [s.klass for s in SOURCES if s.dest == "README.md"]
        regions = [s.region for s in SOURCES if s.dest == "README.md"]
        self.assertEqual(classes, [SEED, BLOCK, BLOCK])
        self.assertEqual(regions, [None, None, "compat"])

    def test_the_template_renders_bullets_and_not_the_heading(self) -> None:
        # The heading is the project's, so a requirements list can hold a bullet
        # the header cannot supply without the region pushing it down the list.
        facts = self.make_project("plugin").facts("0.0.0")
        rendered = R.render_tokens(
            (SOURCES_DIR / self.compat().src).read_text(encoding="utf-8"), facts
        )
        self.assertTrue(rendered.lstrip().startswith("- WordPress"))
        self.assertIn("- PHP **8.1+**", rendered)
        self.assertNotIn("### ", rendered)

    def test_the_region_does_not_generate_the_licence(self) -> None:
        # The header states the licence in WordPress's spelling (`GPL v2 or
        # later`) while a GitHub README and its badge use the SPDX id
        # (`GPL-2.0-or-later`). Rendering one into the other would make the
        # badge disagree with the region, so the licence stays hand-written —
        # and so does the link to the project's own `LICENSE` file.
        facts = self.make_project("plugin").facts("0.0.0")
        rendered = R.render_tokens(
            (SOURCES_DIR / self.compat().src).read_text(encoding="utf-8"), facts
        )
        self.assertNotIn("License", rendered)
        self.assertNotIn("licence", rendered.lower())

    def test_the_skeleton_places_both_regions(self) -> None:
        text = (SOURCES_DIR / "common/blocks/README.skeleton.md").read_text("utf-8")
        self.assertIn(R.BLOCK_START, text)
        self.assertIn(R.BLOCK_END, text)
        self.assertIn("<!-- harness:compat:start -->", text)
        self.assertIn("<!-- harness:compat:end -->", text)

    def test_the_skeleton_writes_the_heading_the_region_does_not(self) -> None:
        # The region is bullets only, so the heading it sits under has to come
        # from somewhere — for a new project, here.
        text = (SOURCES_DIR / "common/blocks/README.skeleton.md").read_text("utf-8")
        self.assertIn("### Requirements", text)
        self.assertLess(
            text.index("### Requirements"),
            text.index("<!-- harness:compat:start -->"),
        )

    def test_the_skeleton_orders_development_after_installation(self) -> None:
        # The defect the program opened on: READMEs led with `## Development`
        # because the skeleton put its markers between the intro and
        # `## Installation`. It is a template position, not an author's mistake.
        text = (SOURCES_DIR / "common/blocks/README.skeleton.md").read_text("utf-8")
        self.assertLess(text.index("## Compatibility"), text.index("## Installation"))
        self.assertLess(text.index("## Installation"), text.index(R.BLOCK_START))
        self.assertLess(text.index(R.BLOCK_START), text.index("## Support"))


class SiteSourceIntegrityTest(unittest.TestCase):
    """The site control plane is generated too, and was uncovered.

    A block payload that carried literal harness markers shipped in
    `sources/site/blocks/AGENTS.site.md` and corrupted the file on the second
    sync. The integrity suite could not see it because it only walked `SOURCES`,
    which is static. The site sources are declared elsewhere, so they are
    checked separately here rather than trusted.
    """

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)
        (self.site / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        (self.site / ".ddev").mkdir()
        (self.site / ".ddev/config.yaml").write_text(
            "name: fixture-site\ntype: wordpress\n", encoding="utf-8"
        )
        project = self.site / "wp-content/plugins/fixture"
        project.mkdir(parents=True)
        (project / ".git").mkdir()
        (project / "fixture.php").write_text(PLUGIN_FIXTURE, encoding="utf-8")

    def test_every_site_template_exists(self) -> None:
        for source in site_sources():
            self.assertTrue(
                (SOURCES_DIR / source.src).is_file(), f"missing template: {source.src}"
            )

    def test_every_site_template_renders(self) -> None:
        facts = site_facts(self.site)
        for source in site_sources():
            with self.subTest(source=source.src):
                R.render_tokens(
                    (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
                )

    def test_no_unrendered_placeholder_remains(self) -> None:
        facts = site_facts(self.site)
        for source in site_sources():
            rendered = R.render_tokens(
                (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
            )
            with self.subTest(source=source.src):
                self.assertNotIn("{{", rendered)

    def test_block_payloads_carry_no_markers(self) -> None:
        # The regression that motivated this class.
        facts = site_facts(self.site)
        for source in site_sources():
            if source.klass != BLOCK:
                continue
            rendered = R.render_tokens(
                (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
            )
            with self.subTest(source=source.src):
                self.assertNotIn(R.BLOCK_START, rendered)
                self.assertNotIn(R.BLOCK_END, rendered)

    def test_site_skill_frontmatter_names_match_their_folders(self) -> None:
        facts = site_facts(self.site)
        for source in site_sources():
            if ".agents/skills/" not in source.dest:
                continue
            folder = source.dest.split("/")[2]
            rendered = R.render_tokens(
                (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
            )
            document = SkillDoc.parse(rendered, fallback_name=folder)
            with self.subTest(source=source.src):
                self.assertEqual(document.errors(folder=folder), [])

    def test_site_destinations_are_unique(self) -> None:
        destinations = [source.dest for source in site_sources()]
        self.assertEqual(len(destinations), len(set(destinations)))

    def test_the_fleet_table_reaches_the_agents_file(self) -> None:
        facts = site_facts(self.site)
        rendered = R.render_tokens(
            (SOURCES_DIR / SITE_AGENTS_BLOCK).read_text(encoding="utf-8"), facts
        )
        self.assertIn("fixture", rendered)
        self.assertIn("1", facts["FLEET_COUNT"])


class FleetSkillTest(FixtureMixin):
    """Fleet skills are authored here and must reach a project in one sync.

    The order matters: `for_project` writes fleet skills first, in the order
    this list declares them, so two syncs of the same input produce the same
    sequence and the output stays byte-identical.
    """

    def test_fleet_skills_are_declared(self) -> None:
        declared = fleet_skills()
        self.assertTrue(declared, "no fleet skill found under sources/skills/")
        for source in declared:
            self.assertEqual(source.klass, OWNED)
            self.assertTrue(source.dest.startswith(".agents/skills/"))
            self.assertTrue((SOURCES_DIR / source.src).is_file(), source.src)

    def test_the_mutation_testing_skill_is_present(self) -> None:
        names = {skill_of(source.dest) for source in fleet_skills()}
        self.assertIn("mutation-testing", names)

    def test_for_project_declares_no_reasonix_destination(self) -> None:
        # ADR 0036: the project's `.agents/skills` is the only copy. A
        # `.reasonix/` destination here would be the mirror coming back.
        for kind in ("plugin", "theme"):
            with self.subTest(kind=kind):
                destinations = [
                    source.dest for source in for_project(self.make_project(kind))
                ]
                self.assertFalse(
                    [d for d in destinations if d.startswith(".reasonix/")],
                    "a project source declares a .reasonix destination",
                )

    def test_every_fleet_skill_is_a_valid_document(self) -> None:
        # A fleet skill ships to every project: a broken frontmatter here is
        # broken everywhere, and the mirror refuses to write an invalid one.
        #
        # Rendered before parsing, because a fleet skill IS a template — the
        # writer renders it, and `SkillDoc` treats a surviving `{{token}}` as an
        # error on purpose. Parsing the raw template instead failed every skill
        # that legitimately names a project fact, such as `release`, which has
        # to say which file carries the version.
        #
        # The documents only. A reference beside a skill has no frontmatter on
        # purpose — the orchestrator does not load it as a skill, the skill's body opens
        # it on demand — so including one here would fail every fleet skill in
        # the suite.
        facts = self.make_project("plugin").facts("0.0.0")
        documents = [
            source
            for source in fleet_skills()
            if Path(source.dest).name == SKILL_FILENAME
        ]
        self.assertTrue(documents)
        for source in documents:
            folder = skill_of(source.dest)
            text = R.render_tokens(
                (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
            )
            document = SkillDoc.parse(text, fallback_name=folder)
            with self.subTest(skill=folder):
                self.assertEqual(document.errors(folder=folder), [])

    def test_a_fleet_skill_reference_is_owned(self) -> None:
        references = [
            source
            for source in fleet_skills()
            if Path(source.dest).name != SKILL_FILENAME
        ]
        self.assertTrue(references, "no fleet skill carries references/")
        for source in references:
            with self.subTest(reference=source.src):
                self.assertEqual(source.klass, OWNED)
                self.assertTrue(source.src.startswith("skills/"))
                self.assertTrue(source.dest.startswith(".agents/skills/"))
                self.assertIn("/references/", source.dest)
                self.assertTrue((SOURCES_DIR / source.src).is_file(), source.src)

    def test_the_writing_skill_carries_six_categories_and_the_dictionary(self) -> None:
        root = ".agents/skills/writing/references"
        relative = {
            Path(source.dest).relative_to(root).as_posix()
            for source in fleet_skills()
            if skill_of(source.dest) == "writing"
            and Path(source.dest).name != SKILL_FILENAME
        }
        self.assertEqual(
            sorted(name for name in relative if "/" not in name),
            [
                "developer-content.md",
                "formatting.md",
                "general-guidelines.md",
                "language-and-grammar.md",
                "linking.md",
                "punctuation.md",
            ],
        )
        # The dictionary, split per letter so a lookup is never a 420 KB load.
        self.assertEqual(
            len([name for name in relative if name.startswith("word-list/")]), 29
        )

    def test_a_reference_carries_no_frontmatter_and_no_template_token(self) -> None:
        # A reference is cut from the mirror: it is material for the skill to
        # open, not a document the agent routes on, and nothing renders it — so
        # a `{{` inside one would ship to thirteen projects verbatim.
        for source in fleet_skills():
            if Path(source.dest).name == SKILL_FILENAME:
                continue
            text = (SOURCES_DIR / source.src).read_text(encoding="utf-8")
            with self.subTest(reference=source.src):
                self.assertFalse(text.startswith("---\n"))
                self.assertNotIn("{{", text)

    def test_no_destination_collides_across_classes(self) -> None:
        collisions = destination_collisions(for_project(self.make_project("plugin")))
        self.assertEqual(collisions, set())


class ToolchainFloorSourcesTest(FixtureMixin):
    """The files that carry the toolchain floor (ADR 0017, ADR 0018, ADR 0019).

    These assert the *templates*, not a project's copy: the floor is only a floor
    if the generated ruleset names the standards and the generated PHPStan config
    includes the rule packages, and a template that quietly stopped doing either
    would leave thirteen projects quietly weaker.
    """

    def make_project_with(self, kind: str, *relatives: str) -> Project:
        """A fixture project, with the named files created first."""
        project = self.make_project(kind)
        for relative in relatives:
            path = project.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}\n", encoding="utf-8")
        return Project.load(project.root)

    def template(self, dest: str) -> str:
        matches = [source for source in SOURCES if source.dest == dest]
        self.assertEqual(len(matches), 1, f"expected one source for {dest}")
        return (SOURCES_DIR / matches[0].src).read_text(encoding="utf-8")

    def render(self, dest: str, project: Project) -> str:
        return R.render_tokens(self.template(dest), project.facts("0.0.0"))

    def test_the_phpstan_config_is_generated_and_its_hatch_is_seeded(self) -> None:
        # The pair matters: `owned` alone would destroy the project's own
        # parameters, and a seed alone is what drifted in the first place.
        classes = {source.dest: source.klass for source in SOURCES}
        self.assertEqual(classes[".config/phpstan.neon"], OWNED)
        self.assertEqual(classes[".config/phpstan-project.neon"], SEED)

    def test_the_generated_phpstan_config_includes_the_hatch(self) -> None:
        # A seed nothing includes is a file the project edits to no effect.
        self.assertIn(
            "phpstan-project.neon", self.render(".config/phpstan.neon", self.make_project("theme"))
        )

    def test_the_phpstan_cache_lives_in_the_projects_own_cache_directory(self) -> None:
        # PHPStan's default is `<tmp>/phpstan` inside the container, which is
        # already cached and already fast — 4.5 s warm against 30.6 s cold — and
        # does not survive a rebuild, which recreates the container and `/tmp`
        # with it. `.cache/` is bind-mounted into it, gitignored in every project
        # and excluded from the release archive, so the cache outlives the
        # container and never ships.
        #
        # `../` because PHPStan resolves `tmpDir` from *this file's* directory,
        # the way it resolves `includes` and `excludePaths` — measured rather
        # than assumed: `.cache/phpstan` here created `.config/.cache/phpstan`,
        # inside the tracked directory the cache must not land in.
        rendered = self.render(".config/phpstan.neon", self.make_project("plugin"))
        self.assertIn("tmpDir: ../.cache/phpstan", rendered)
        self.assertNotIn("tmpDir: .cache/", rendered)

    def test_the_generated_phpstan_config_names_the_floor(self) -> None:
        # Read from `harness/inspect.py`'s constants rather than copied here.
        # The register that produced this test measured the floor declared in
        # four places — the template, the two literals that used to be here, the
        # constants, and `test_inspect.py`'s fixtures built *from* the constants
        # — with only the literals compared to the template. The constants are
        # the declaration and this template is its use; deriving the tuple from
        # the template instead was the other answer the register offered, and it
        # is not taken: it would leave the check unable to disagree with the
        # template, which is the self-agreement ADR 0017 was written about.
        rendered = self.render(".config/phpstan.neon", self.make_project("plugin"))
        for include in inspect.PHPSTAN_FLOOR_INCLUDES:
            with self.subTest(include=include):
                self.assertIn(
                    include,
                    rendered,
                    f"sources/php/phpstan.neon no longer includes {include!r}, "
                    "which harness/inspect.py's PHPSTAN_FLOOR_INCLUDES declares "
                    "the floor",
                )
        self.assertIn(
            f"level: {inspect.PHPSTAN_LEVEL_FLOOR}",
            rendered,
            "sources/php/phpstan.neon's level is not "
            "harness/inspect.py's PHPSTAN_LEVEL_FLOOR",
        )

    def test_a_plugin_gets_its_analysis_bootstrap_named(self) -> None:
        project = self.make_project_with("plugin", ".config/phpstan-bootstrap.php")
        rendered = R.render_tokens(self.template(".config/phpstan.neon"), project.facts("0.0.0"))
        self.assertIn("    bootstrapFiles:\n        - phpstan-bootstrap.php", rendered)

    def test_a_theme_does_not_name_a_bootstrap_it_does_not_have(self) -> None:
        rendered = self.render(".config/phpstan.neon", self.make_project("theme"))
        self.assertNotIn("bootstrapFiles", rendered)

    def test_phpstan_is_told_the_same_php_as_the_ruleset(self) -> None:
        # PHPStan analyses against the PHP it is *running on* — 8.4 in this
        # container — unless `phpVersion` says otherwise, so a project's declared
        # floor would go unchecked while PHPCompatibilityWP checked the
        # declaration. Two tools, two languages. The value comes from the same
        # fact `testVersion` does, so they cannot disagree.
        for kind in ("plugin", "theme"):
            facts = self.make_project(kind).facts("0.0.0")
            rendered = R.render_tokens(
                self.template(".config/phpstan.neon"), facts
            )
            major, minor = facts["PROJECT_PHP_MIN"].split(".")[:2]
            with self.subTest(kind=kind):
                self.assertIn(
                    f"phpVersion: {major}{int(minor):02d}00", rendered
                )
                self.assertIn(
                    f'testVersion" value="{facts["PROJECT_PHP_MIN"]}-"',
                    self.render(".config/phpcs.xml", self.make_project(kind)),
                )

    def test_the_generated_phpcs_ruleset_names_the_floor(self) -> None:
        # The same reading as the PHPStan config above, from the other constant:
        # a package the floor installs and the ruleset does not reference is a
        # package nothing runs, which is the ADR 0017 defect itself.
        rendered = self.render(".config/phpcs.xml", self.make_project("plugin"))
        for rule in inspect.PHPCS_FLOOR_RULES:
            with self.subTest(rule=rule):
                self.assertIn(
                    f'<rule ref="{rule}"/>',
                    rendered,
                    f"sources/php/config__phpcs.xml no longer references {rule!r}, "
                    "which harness/inspect.py's PHPCS_FLOOR_RULES declares the floor",
                )

    def test_the_package_merge_declares_what_it_supersedes(self) -> None:
        # `split_harness_directives` also refuses a template that writes and
        # deletes one key, so running it here makes that a suite failure.
        for kind in ("plugin", "theme"):
            project = self.make_project_with(kind, "package.json")
            sources = [
                source
                for source in for_project(project)
                if source.dest == "package.json" and source.klass == MERGE
            ]
            self.assertEqual(len(sources), 1, kind)
            patch = json.loads(
                R.render_tokens(
                    (SOURCES_DIR / sources[0].src).read_text(encoding="utf-8"),
                    project.facts("0.0.0"),
                )
            )
            body, remove = R.split_harness_directives(patch)
            with self.subTest(kind=kind):
                self.assertNotIn("x-harness", body)
                self.assertIn("lint-js", remove["scripts"])
                self.assertIn("zip-theme", remove["scripts"])
                self.assertIn("eslint", remove["devDependencies"])
                # Nothing front-end is declared — that is the shape that
                # inherits the tool's rules instead of shadowing them. The
                # `prettier` *key* goes too, because it names a package the
                # project no longer has.
                #
                # The check is against the shadow set rather than against the
                # `devDependencies` key existing at all: the merge declares
                # `@nanonets/graft` there (ADR 0026), and it is not a package
                # `@wordpress/scripts` ships, so declaring it shadows nothing.
                # A name from `FRONT_END_SHADOWS` in this body still fails.
                self.assertEqual(
                    [
                        name
                        for name in sorted(set(body.get("devDependencies", {})))
                        if name in inspect.FRONT_END_SHADOWS
                    ],
                    [],
                )
                self.assertNotIn("prettier", body)
                self.assertEqual(remove[R.ROOT], ["prettier"])
                for name in (
                    "@wordpress/eslint-plugin",
                    "@wordpress/prettier-config",
                    "@wordpress/stylelint-config",
                    "prettier",
                ):
                    self.assertIn(name, remove["devDependencies"])

    def test_the_inspector_and_the_merge_agree_on_the_shadows(self) -> None:
        # Two lists of the same thing is the drift this fleet keeps finding, and
        # `inspect.py` cannot read a merge template at run time: it runs against
        # a project, not against `sources/`.
        for kind in ("plugin", "theme"):
            project = self.make_project_with(kind, "package.json")
            source = next(
                source
                for source in for_project(project)
                if source.dest == "package.json" and source.klass == MERGE
            )
            patch = json.loads(
                R.render_tokens(
                    (SOURCES_DIR / source.src).read_text(encoding="utf-8"),
                    project.facts("0.0.0"),
                )
            )
            body, remove = R.split_harness_directives(patch)
            with self.subTest(kind=kind):
                self.assertEqual(
                    sorted(remove["devDependencies"]),
                    sorted(inspect.FRONT_END_SHADOWS),
                )
                # And the template declares none of them, which is the whole
                # point: `inspect` reports a declaration, the merge deletes it.
                # The one key it does declare is `@nanonets/graft`, and the
                # assertion is that it is outside the set `inspect` walks.
                self.assertEqual(
                    sorted(
                        name
                        for name in body.get("devDependencies", {})
                        if name in inspect.FRONT_END_SHADOWS
                    ),
                    [],
                )

    def test_a_theme_supersedes_the_test_scripts_it_does_not_have(self) -> None:
        # A generated script is a statement that the project has the thing it
        # runs, and a theme has no test layer (ADR 0009).
        rendered_sources = {
            source.dest: source
            for source in for_project(self.make_project_with("theme", "package.json"))
            if source.dest == "package.json"
        }
        patch = json.loads(
            R.render_tokens(
                (SOURCES_DIR / rendered_sources["package.json"].src).read_text(encoding="utf-8"),
                self.make_project("theme").facts("0.0.0"),
            )
        )
        _, remove = R.split_harness_directives(patch)
        for name in ("test", "test:js", "test:e2e", "test:integration"):
            with self.subTest(name=name):
                self.assertIn(name, remove["scripts"])


class SourceShipsSomewhereTest(unittest.TestCase):
    """B3 — a `sources/` template that ships nowhere.

    `sources.py` validates that a template exists, renders for both kinds and
    leaves no `{{` behind, and every one of those can pass for a source whose
    `condition` can never hold: a false condition is a *legal* source, and its
    template then stops shipping with nothing to notice. It is `script-target`
    one level up -- that check catches a `package.json` naming a file the
    project does not have, and this catches a source naming a destination no
    project has.

    Read from the registry rather than from a list, because a list is the copy
    that drifts; the fleet count in `test_doc_claims.py` is read the same way.
    Measured on 2026-09-27, which is why this is a **guard and not a repair**:
    all 24 destinations reach at least one project and appear in at least one
    project's manifest.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.projects, _ = load_projects(DEFAULT_SITE)

    def fleet_manifests(self) -> list[dict]:
        manifests = []
        for project in self.projects:
            path = project.root / ".harness/manifest.json"
            if not path.is_file():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            files = data.get("files")
            manifests.append(files if isinstance(files, dict) else {})
        return manifests

    def parked_kinds(self) -> set[str]:
        """Project kinds the registry currently holds no project of.

        A source scoped to a kind the fleet has none of ships nowhere, and
        that is the one legitimate way to ship nowhere: ADR 0039 retired the
        themes, and ADR 0040's scaffolded theme is what brings them back. A
        *condition* that never holds is still a finding — this carve-out is
        about scope, which is a decision, not about a condition, which can rot
        silently.
        """
        return {ALL} | {project.kind for project in self.projects}

    def test_every_source_is_selected_by_at_least_one_project(self) -> None:
        if not self.projects:
            self.skipTest(
                f"no git repository under {DEFAULT_SITE}/wp-content -- the "
                "guard is about a fleet that is not on this machine"
            )
        reached: set[str] = set()
        for project in self.projects:
            reached.update(source.dest for source in for_project(project))
        kinds = self.parked_kinds()
        missing = sorted(
            f"{source.src} -> {source.dest}"
            for source in SOURCES
            if source.dest not in reached
            and not (set(source.scope) - kinds)
        )
        self.assertEqual(
            missing,
            [],
            "no project in the registry receives these templates, so they ship "
            "nowhere -- and no validation in sources.py would say so: a source "
            "with a false condition is a legal source. Sources scoped to a "
            "kind the fleet has no project of are exempt (ADR 0039 retired the "
            "themes; the scaffolded theme of ADR 0040 un-parks them)",
        )

    def test_every_source_appears_in_at_least_one_manifest(self) -> None:
        if not self.projects:
            self.skipTest(
                f"no git repository under {DEFAULT_SITE}/wp-content -- the "
                "guard is about a fleet that is not on this machine"
            )
        manifests = self.fleet_manifests()
        self.assertTrue(manifests, "no project carries a .harness/manifest.json")
        kinds = self.parked_kinds()
        missing = sorted(
            f"{source.src} -> {source.dest}"
            for source in SOURCES
            if not any(source.dest in manifest for manifest in manifests)
            and not (set(source.scope) - kinds)
        )
        self.assertEqual(
            missing,
            [],
            "these templates are declared in sources.py and no project's "
            "manifest records ever writing where they go. Sources scoped to a "
            "kind the fleet has no project of are exempt (ADR 0039 retired the "
            "themes; the scaffolded theme of ADR 0040 un-parks them)",
        )


class ScaffoldSourceIntegrityTest(unittest.TestCase):
    """The third channel's coverage contract (ADR 0040).

    The sync contract renders every declared source for a plugin's facts and
    a theme's facts; a scaffold template renders from different facts — a
    slug and a token configuration — and ships once, into a project that
    does not exist yet. Forcing it into the plugin/theme halves would be the
    wrong contract rather than a wider one, so the channel gets its own: the
    same guarantees (the template exists, renders, leaves no `{{`), asserted
    against the scaffold's own fixture.
    """

    @classmethod
    def setUpClass(cls) -> None:
        from harness import scaffold as S

        cls.scaffold = S
        cls.tokens = S.load_preset("default")
        cls.facts = S.scaffold_facts("alpha", cls.tokens)

    def test_every_template_exists(self) -> None:
        for entry in self.scaffold.TEMPLATES:
            with self.subTest(template=entry.src):
                self.assertTrue(
                    (SOURCES_DIR / "scaffold" / entry.src).is_file(),
                    f"missing scaffold template: {entry.src}",
                )

    def test_every_template_renders_for_a_scaffold_fixture(self) -> None:
        for entry in self.scaffold.TEMPLATES:
            with self.subTest(template=entry.src):
                R.render_tokens(
                    (SOURCES_DIR / "scaffold" / entry.src).read_text(encoding="utf-8"),
                    self.facts,
                )

    def test_no_template_leaves_an_unrendered_placeholder(self) -> None:
        for entry in self.scaffold.TEMPLATES:
            rendered = R.render_tokens(
                (SOURCES_DIR / "scaffold" / entry.src).read_text(encoding="utf-8"),
                self.facts,
            )
            with self.subTest(template=entry.src):
                self.assertNotIn("{{", rendered)

    def test_no_template_is_declared_for_sync(self) -> None:
        # The disjointness that keeps the channels honest. Destinations may
        # overlap on purpose (the merges need files to merge into); the
        # *declarations* never may.
        sync_srcs = {source.src for source in SOURCES}
        self.assertEqual(
            [entry.src for entry in self.scaffold.TEMPLATES if entry.src in sync_srcs],
            [],
        )

    def test_no_destination_is_claimed_twice(self) -> None:
        dests = [entry.dest for entry in self.scaffold.TEMPLATES]
        self.assertEqual(len(dests), len(set(dests)))

    def test_the_file_set_satisfies_the_adoption_contract(self) -> None:
        # What sync expects to find: the merges' two targets, the identity
        # files detection reads, and the lines files it appends to. A file
        # missing here is a first `sync --project` that errors instead of
        # adopting.
        dests = set(self.scaffold.render_set("alpha", self.tokens))
        for dest in (
            "style.css",
            "theme.json",
            "templates/index.html",
            "package.json",
            "composer.json",
            ".gitignore",
            ".distignore",
            ".config/tokens.json",
        ):
            with self.subTest(dest=dest):
                self.assertIn(dest, dests)

    def test_the_readme_seed_names_no_lowercase_wordpress_tag(self) -> None:
        # Theme Check reads every readme.txt for the capital-W spelling, and
        # the seed carried `Tags: wordpress` -- a REQUIRED finding every
        # scaffolded theme was born with. The line is gone from the seed;
        # existing projects own their readme.txt and are untouched.
        skeleton = (
            SOURCES_DIR / "common/blocks/readme-txt.skeleton.txt"
        ).read_text(encoding="utf-8")
        self.assertNotIn("Tags: wordpress", skeleton)


if __name__ == "__main__":
    unittest.main()
