"""Claims the documents make, read back against the registry.

A process step that names the wrong fleet is a step that gets skipped for the
projects it does not name. "Raising the floor" said *all seven projects* for as
long as the fleet was thirteen, and the raise that followed reported itself
finished with `updatronix` at 167 PHPStan findings and `anrh-theme` at 54 —
neither had ever had `bin/harness lint` run on it.

The claim is a fact about ``harness/registry.py``, so it is read from there
rather than counted by hand here. That is also why this file exists rather than
a note in the document: a count in prose is a copy of a fact, and a copy drifts.
"""

from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

from harness import inspect
from harness.registry import DEFAULT_SITE, load_projects
from harness.sources import CLASSES, SOURCES

REPO = Path(__file__).resolve().parent.parent
TOOLCHAIN = REPO / "docs/TOOLCHAIN.md"

# The words a document uses for a count. Not every number a document can want:
# the fleet grows by one at a time, and a claim about forty projects would be a
# different document.
NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
}

# `<quantifier> <word> project(s)` — the shape a fleet-count claim has.
#
# The quantifier is required, and it is what separates a claim about the fleet
# from the two sentences a loose pattern matched: "one project at a time, while
# someone was pushing" and "two projects unfinished" are about a part of the
# fleet, not about its size. `all thirteen projects` and `across thirteen
# projects` are the two claims the section makes, and both were `seven` until
# they were corrected.
# `twenty-four`, `sixteen` — a document may write a number either way, so the
# word is turned into one here rather than listed twice.
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
        "seventy": 70, "eighty": 80, "ninety": 90}


def count_word(word: str) -> int:
    """A number as a document writes it: `sixteen`, `twenty-four`."""
    parts = word.lower().split("-")
    total = 0
    for part in parts:
        if part in NUMBER_WORDS:
            total += NUMBER_WORDS[part]
        elif part in TENS:
            total += TENS[part]
        else:
            raise AssertionError(f"no number for {part!r}")
    return total


COUNT_CLAIM = re.compile(
    r"\b(?:all|across|against)\s+(" + "|".join(NUMBER_WORDS) + r")\s+projects?\b",
    re.IGNORECASE,
)


def section(text: str, heading: str) -> str:
    """One `##` section, heading included, up to the next `##`."""
    start = text.index(heading)
    end = text.find("\n## ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


class RaiseProcessFleetCountTest(unittest.TestCase):
    """The raise process names the fleet the registry finds.

    Scoped to "Raising the floor" and not to the whole document: the sections
    above it describe the state *before* the split, when seven projects were
    adopted, and those sentences are history rather than a claim. A process step
    is not history — it is read as an instruction, by someone deciding which
    projects to run a command against.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = TOOLCHAIN.read_text(encoding="utf-8")
        cls.raise_section = section(cls.text, "## Raising the floor")
        cls.projects, _ = load_projects(DEFAULT_SITE)

    def test_the_section_makes_a_count_claim_to_check(self) -> None:
        # If the wording changes such that no count is claimed, this test has
        # nothing to say and would pass silently. It says so instead.
        self.assertTrue(
            COUNT_CLAIM.findall(self.raise_section),
            "the raise process no longer states how many projects it measures",
        )

    def test_every_count_matches_the_registry(self) -> None:
        found = COUNT_CLAIM.findall(self.raise_section)
        expected = len(self.projects)
        for word in found:
            with self.subTest(word=word):
                self.assertEqual(
                    NUMBER_WORDS[word.lower()],
                    expected,
                    f"the raise process says {word!r}; harness/registry.py finds "
                    f"{expected} project(s) under {DEFAULT_SITE}",
                )

    def test_the_registry_is_actually_readable(self) -> None:
        # A count of zero would make the assertion above vacuous, and a bare
        # checkout of the generator has no fleet to count. Say which it is.
        if not self.projects:
            self.skipTest(
                f"no git repository under {DEFAULT_SITE}/wp-content — the claim "
                "is about a fleet that is not on this machine"
            )


if __name__ == "__main__":
    unittest.main()


class InspectCheckCountTest(unittest.TestCase):
    """The count in `inspect.py`'s docstring, read back from the checks.

    The same defect as the fleet count this file was written for, one file
    closer: the docstring said "Fourteen checks" while the module ran fourteen,
    and a check added without touching the sentence leaves a reader with a
    number that describes code nobody has. The checks are a tuple in the module
    now, so the count has a source and the prose can be held to it.

    The number is read through `count_word`, like the document counts below and
    for the same reason: the module ran twenty checks until ADR 0024, and a
    lookup against the single-word lexicon could not express the twenty-first.
    """

    def test_the_docstring_counts_the_checks_that_run(self) -> None:
        source = (REPO / "harness/inspect.py").read_text(encoding="utf-8")
        docstring = source[: source.index('"""', 3)]
        match = re.search(
            r"\b(" + "|".join(NUMBER_WORDS) + r"(?:-\w+)?)\s+checks\b",
            docstring,
            re.IGNORECASE,
        )
        self.assertIsNotNone(match, "the docstring states no count of its checks")
        self.assertEqual(
            count_word(match.group(1)),
            len(inspect.CHECKS),
            "the docstring's count and the checks it describes have drifted apart",
        )

    def test_every_check_the_module_defines_is_in_the_tuple(self) -> None:
        # `inspect()` walks `CHECKS`, so a check defined and left out of it is a
        # check that never runs — and one no test of its own would notice.
        source = (REPO / "harness/inspect.py").read_text(encoding="utf-8")
        defined = set(re.findall(r"^(def _[a-z_]+\(project: Project\))", source, re.MULTILINE))
        listed = {f"def {check.__name__}(project: Project)" for check in inspect.CHECKS}
        self.assertEqual(defined, listed)


class DocumentedCountsTest(unittest.TestCase):
    """Prose counts, read back from the modules they describe.

    Two of them had drifted the same way, and both were read rather than
    counted: `docs/TOOLCHAIN.md` said `inspect.py` "has eight checks" while the
    module ran fourteen, and "Eight of its twelve checks are floor-related" while
    the tuple of floor checks held nine — and its list was missing the check
    added in between. A count in prose is a copy of a fact, and a copy drifts;
    these read the source.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.toolchain = TOOLCHAIN.read_text(encoding="utf-8")
        cls.manifest = (REPO / "docs/MANIFEST.md").read_text(encoding="utf-8")

    def test_the_inspect_count_in_the_toolchain_document(self) -> None:
        match = re.search(
            r"`harness/inspect\.py` has (\w+(?:-\w+)?) checks\b", self.toolchain
        )
        self.assertIsNotNone(match, "TOOLCHAIN.md states no number of checks")
        self.assertEqual(
            count_word(match.group(1)), len(inspect.CHECKS), match.group(0)
        )

    def test_the_floor_check_count_in_the_toolchain_document(self) -> None:
        match = re.search(
            r"(\w+(?:-\w+)?) of its (\w+(?:-\w+)?) checks are floor-related",
            self.toolchain,
        )
        self.assertIsNotNone(match, "TOOLCHAIN.md states no floor-related count")
        self.assertEqual(
            count_word(match.group(1)), len(inspect.FLOOR_CHECKS), match.group(0)
        )
        self.assertEqual(count_word(match.group(2)), len(inspect.CHECKS), match.group(0))

    def test_every_floor_check_is_named_in_the_toolchain_document(self) -> None:
        # The count is only half of it: the list under it is what a reader uses,
        # and `php-floor` was missing from that list while the count said eight.
        # The names are the `check` each Finding carries, which is also what
        # `doctor` prints, so they are spelled out here rather than derived from
        # a tuple of functions that does not carry them.
        section = self.toolchain[self.toolchain.index("## What the checks do with this"):]
        section = section[: section.index("\n## ", 1)]
        for name in (
            "phpstan-level",
            "package-json",
            "stale-lock",
            "legacy-toolchain",
            "phpstan-floor",
            "phpcs-floor",
            "php-floor",
            "script-target",
            "front-end-shadow",
        ):
            with self.subTest(name=name):
                self.assertIn(f"`{name}`", section)

    def test_the_source_and_skill_counts_in_the_manifest(self) -> None:
        match = re.search(
            r"(\w+(?:-\w+)?) sources, plus every skill under `sources/skills/` "
            r"\((\w+(?:-\w+)?) today\)",
            self.manifest,
        )
        self.assertIsNotNone(match, "MANIFEST.md states no source or skill count")
        self.assertEqual(count_word(match.group(1)), len(SOURCES), match.group(0))
        self.assertEqual(
            count_word(match.group(2)),
            len([p for p in (REPO / "sources/skills").iterdir() if p.is_dir()]),
            match.group(0),
        )


class CounterfactualCapTest(unittest.TestCase):
    """The cap the gate applies, and the policy the document states.

    How much of a diff gets checked is a decision about how long a push may
    take, so it is recorded in `DESIGN.md` section 5 with the cost it was taken
    under — and the runtime is where it is applied. A document that says twelve
    while the runtime defaults to something else is the drift this file exists
    for, one number further along.
    """

    def test_the_documented_cap_is_the_one_the_runtime_applies(self) -> None:
        design = (REPO / "DESIGN.md").read_text(encoding="utf-8")
        documented = re.search(
            r"\*\*The cap, and why it is (\w+(?:-\w+)?)\.\*\*", design
        )
        self.assertIsNotNone(documented, "DESIGN.md no longer states the cap")
        runtime = (REPO / "sources/common/runtime/bin__harness").read_text(
            encoding="utf-8"
        )
        applied = re.search(r"HARNESS_COUNTERFACTUAL_MAX:-(\d+)", runtime)
        self.assertIsNotNone(applied, "the runtime no longer defaults the cap")
        self.assertEqual(
            count_word(documented.group(1)),
            int(applied.group(1)),
            "the cap in DESIGN.md and the cap in the runtime have drifted apart",
        )

    def test_the_document_states_the_cost_the_cap_was_chosen_under(self) -> None:
        # The number is only defensible with the seconds beside it: this is the
        # one decision in the round that trades coverage for time, and the
        # register that asked for it asked for the measurement with it.
        design = (REPO / "DESIGN.md").read_text(encoding="utf-8")
        section = design[design.index("**The cap, and why it is"):]
        section = section[: section.index("\n\n## ")] if "\n\n## " in section else section
        for measured in ("93 s", "98 s", "8.2 s", "191 s", "317 s"):
            with self.subTest(measured=measured):
                self.assertIn(measured, section)


class TwoClassificationsTest(unittest.TestCase):
    """C2 — the pairing the author has to be able to find.

    The `// counterfactual: equivalent` marker and `@infection-ignore-all` are
    two gates' claims, with different mutator sets and different granularity, and
    the round that produced this register ran one of them and pushed. The
    sentence lives where the author reads it — `DESIGN.md` section 5 and the
    `test-author` skill — and it is checked here rather than trusted, because
    prose is what failed twice.
    """

    def flat(self, path: Path) -> str:
        return " ".join(path.read_text(encoding="utf-8").split())

    def test_section_5_says_which_mechanism_owns_which_claim(self) -> None:
        design = (REPO / "DESIGN.md").read_text(encoding="utf-8")
        five = " ".join(section(design, "## 5. Anti-tautology").split())
        self.assertIn("two gates' claims, and a sweep runs both", five)
        self.assertIn("The marker is what `counterfactual` reads", five)
        self.assertIn("`@infection-ignore-all` is what Infection reads", five)

    def test_the_test_author_skill_says_a_sweep_runs_both(self) -> None:
        skill = self.flat(REPO / "sources/skills/test-author/SKILL.md")
        self.assertIn("A classification is one gate's claim, and there are two gates", skill)
        self.assertIn("`@infection-ignore-all`", skill)
        self.assertIn("`bin/harness mutation`", skill)

    def test_the_run_names_the_gate_it_did_not_run(self) -> None:
        # The report and the prose are two halves of one item: a reader who has
        # just read `CLASSIFIED equivalent` is the reader the sentence is for.
        runtime = (REPO / "sources/common/runtime/bin__harness").read_text(
            encoding="utf-8"
        )
        self.assertIn("_counterfactual_other_gate_note", runtime)
        self.assertIn("Run \\`bin/harness mutation\\` too", runtime)


class RegisterReferenceNoteTest(unittest.TestCase):
    """C4 — a register's line references are dated notes, and the notes are checked.

    R9 and S8 were both this item, and the second failed on its own premise: the
    round-two register said its references were readings at `cc3efd5`, and a probe
    showed they are at `ba682d1`. A note nothing verifies is prose, and prose is
    what failed twice — so what is asserted is the note, not the numbers: the
    commit it names has to resolve in this repository, and the command that
    re-derives a reference has to be written beside it. Whether a reference is
    *correct* is a probe's job, not a test's. A register carrying no `:<line>`
    reference is exempt from the note and has to say so, or the exemption is
    silence and nothing would notice the next round that needed one.
    """

    REFERENCE = re.compile(r":[0-9]{3,4}\b")
    STANDING = re.compile(r"as it stood at\s+`([0-9a-f]{7,40})`")
    EXEMPTION = re.compile(r"carries no line reference", re.IGNORECASE)

    def registers(self) -> list[Path]:
        return sorted((REPO / "docs").glob("GATES-*TASKS.md"))

    def test_the_registers_are_found_by_name_rather_than_listed(self) -> None:
        # A list is the copy that drifts: the next round writes a fourth register.
        found = [path.name for path in self.registers()]
        self.assertIn("GATES-TASKS.md", found)
        self.assertTrue(found, "no GATES register under docs/")

    def test_every_register_dates_its_references_or_says_it_has_none(self) -> None:
        for path in self.registers():
            text = path.read_text(encoding="utf-8")
            with self.subTest(register=path.name):
                if not self.REFERENCE.search(text):
                    self.assertRegex(
                        text,
                        self.EXEMPTION,
                        f"{path.name} carries no line reference and does not say so",
                    )
                    continue
                notes = self.STANDING.findall(text)
                self.assertTrue(
                    notes,
                    f"{path.name} carries line references and no note dating them "
                    "to a commit",
                )
                for sha in notes:
                    resolved = subprocess.run(
                        ["git", "-C", str(REPO), "rev-parse", "--verify", f"{sha}^{{commit}}"],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(
                        resolved.returncode,
                        0,
                        f"{path.name} dates its references to {sha}, which does not "
                        "resolve in this repository",
                    )
                    self.assertIn(
                        f"git show {sha}:sources/common/runtime/bin__harness",
                        text,
                        f"{path.name} names no command that re-derives a reference "
                        f"at {sha}",
                    )


class SiteSkillClaimsTest(unittest.TestCase):
    """The site control plane's skills, read back from `sources/`.

    The skills at the site root are templates like any other, so a fact they
    state is a fact `sync` renders — and `.reasonix/` is gitignored, so nothing
    in a project's own tree would notice one going stale. `graft` said "fourteen
    repositories" for two rounds after the fleet was twelve, and the `harness`
    skill said "twenty-two sources" and gave a five-class ownership table where
    `DESIGN.md` gives seven. A count here is a copy of a fact, and a copy drifts;
    these read the source.
    """

    SITE = REPO / "sources/site/reasonix"

    def flat(self, relative: str) -> str:
        return (self.SITE / relative).read_text(encoding="utf-8")

    def test_the_harness_skill_counts_the_sources_sync_writes(self) -> None:
        text = self.flat("harness/SKILL.md")
        match = re.search(r"(\w+(?:-\w+)?)\s+sources `sync` writes", text)
        self.assertIsNotNone(match, "the site harness skill states no source count")
        self.assertEqual(count_word(match.group(1)), len(SOURCES), match.group(0))

    def test_the_harness_skill_names_every_ownership_class(self) -> None:
        # The table is what a reader uses to decide where a fix belongs, so a
        # class left out of it is a class nobody finds a definition of.
        text = self.flat("harness/SKILL.md")
        for name in CLASSES:
            with self.subTest(name=name):
                self.assertIn(f"`{name}`", text)

    def test_the_graft_skill_takes_the_fleet_count_from_the_token(self) -> None:
        # The one fact a site skill may not spell out: the fleet grows and
        # shrinks, and a number written here is a number the next round leaves
        # behind. `AGENTS.site.md` already renders `{{FLEET_COUNT}}`.
        text = self.flat("graft/SKILL.md")
        self.assertIn("{{FLEET_COUNT}}", text)
        self.assertNotRegex(
            text,
            r"\b(?:eleven|twelve|thirteen|fourteen|\d+)\s+repositories\b",
            "the fleet count is written out rather than rendered from a token",
        )

    def test_the_harness_skill_counts_the_shapes_the_manifest_declares(self) -> None:
        # §10 left the site skills' figures other than the source count and the
        # ownership classes unchecked. Both of these are copied from
        # `docs/MANIFEST.md`, and a copy drifts: read the document, not the
        # skill.
        manifest = (REPO / "docs/MANIFEST.md").read_text(encoding="utf-8")
        shapes = section(manifest, "## 1. The five shapes")
        # The header row is `| shape | … |`; the rule under it is `|---|---|`,
        # which does not open with a space and is not a row.
        declared = len(re.findall(r"^\| (?!shape\b)", shapes, re.MULTILINE))
        text = self.flat("harness/SKILL.md")
        match = re.search(r"the contract: the (\w+(?:-\w+)?) project shapes", text)
        self.assertIsNotNone(match, "the site harness skill states no shape count")
        self.assertEqual(count_word(match.group(1)), declared, match.group(0))

    def test_the_harness_skill_counts_the_checks_the_manifest_says_are_done(self) -> None:
        # The sentence wraps, so the pattern allows the break: "all six are
        # implemented" is one logical line in a rendered document and two in the
        # template, and a line-based pattern would read neither.
        manifest = (REPO / "docs/MANIFEST.md").read_text(encoding="utf-8")
        listed = section(manifest, "## 6. Checks worth encoding")
        implemented = len(re.findall(r"^\d+\. ", listed, re.MULTILINE))
        text = self.flat("harness/SKILL.md")
        match = re.search(r"all (\w+(?:-\w+)?) are\s+implemented", text)
        self.assertIsNotNone(match, "the site harness skill states no check count")
        self.assertEqual(count_word(match.group(1)), implemented, match.group(0))

    def test_the_fleet_skill_counts_its_own_onboarding_steps(self) -> None:
        # A step count that disagrees with the list under it is how a reader
        # skips the step that was added last.
        text = self.flat("fleet/SKILL.md")
        steps = section(text, "## 2 · Onboard before you edit")
        listed = len(re.findall(r"^\d+\. ", steps, re.MULTILINE))
        match = re.search(r"(\w+) steps, in order", text)
        self.assertIsNotNone(match, "the site fleet skill states no step count")
        self.assertEqual(count_word(match.group(1)), listed, match.group(0))


class SiteBlockClaimsTest(unittest.TestCase):
    """The site root's own `AGENTS.md` block, read back from what it names.

    `sources/site/blocks/AGENTS.site.md` is the front door: it is what an agent
    at the site root reads first, and it is written into a file no project
    carries, so only this file can hold it. Its figures are the same kind — a
    count of the launcher, a list of playbooks that have to exist — and they
    were unchecked until now.
    """

    BLOCK = REPO / "sources/site/blocks/AGENTS.site.md"

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = cls.BLOCK.read_text(encoding="utf-8")

    def test_the_block_counts_the_launcher_it_describes(self) -> None:
        # The two-file rule turns on this number: a reader who is told the
        # launcher is five lines can tell it apart from the runtime at a glance.
        match = re.search(r"launcher\*\* — (\w+(?:-\w+)?) lines\b", self.text)
        self.assertIsNotNone(match, "the block states no line count for the launcher")
        self.assertEqual(
            count_word(match.group(1)),
            len((REPO / "bin/harness").read_text(encoding="utf-8").splitlines()),
            match.group(0),
        )

    def test_the_block_names_playbooks_that_exist(self) -> None:
        # A pointer to a skill no project carries sends a reader looking for a
        # folder that is not there, which S14 was.
        match = re.search(r"`\.agents/skills/<role>/SKILL\.md` \(([^)]+)\)", self.text)
        self.assertIsNotNone(match, "the block names no role playbooks")
        folders = {path.name for path in (REPO / "sources/skills").iterdir() if path.is_dir()}
        named = re.findall(r"`([a-z][a-z0-9-]*)`", match.group(1))
        self.assertTrue(named, "the block's playbook list is empty")
        for name in named:
            with self.subTest(name=name):
                self.assertIn(name, folders, f"the block names {name!r}, which is no skill")

    def test_the_block_renders_the_fleet_count(self) -> None:
        # Same rule as the graft skill's: the fleet grows and shrinks, and the
        # table under it is rendered (`site.py`'s `fleet_table`), so a number
        # written here is a number the next onboarding leaves behind.
        self.assertIn("{{FLEET_COUNT}}", self.text)
        self.assertIn("{{FLEET_TABLE}}", self.text)
        self.assertNotRegex(
            self.text,
            r"\b(?:eleven|twelve|thirteen|fourteen|\d+)\s+git repositories\b",
            "the fleet count is written out rather than rendered from a token",
        )


class LiveDocumentFleetCountTest(unittest.TestCase):
    """The contract documents state the fleet the registry finds.

    Five documents are the contract — `DESIGN.md` the design, `docs/MANIFEST.md`
    the migration, `docs/TOOLCHAIN.md` the floor, `README.md` and `AGENTS.md` the
    onboarding — and each draws the fleet or says how big it is. `DESIGN.md`'s
    tree said "thirteen project repositories" while the fleet was twelve.

    Only the *orientation* shape is checked. A measurement is not: "measured
    over the thirteen repositories" and "the first `sync` touched all thirteen
    projects" are true statements about a day, and a guard that refused them
    would refuse the record along with the claim. A round register and an ADR are
    left alone for the same reason, one document further out.
    """

    NUMBER = "(?:" + "|".join(NUMBER_WORDS) + r"|\d+)"
    CLAIM = re.compile(
        r"\b(" + NUMBER + r")\s+projects?\s+under\b"
        r"|\b(" + NUMBER + r")\s+project\s+repositories\b"
        r"|\bthe fleet'?s\s+(" + NUMBER + r")\s+(?:\w+\s+)?projects?\b",
        re.IGNORECASE,
    )

    def documents(self) -> list[Path]:
        # Named, not globbed: "which documents are the contract" is a judgement a
        # filename pattern cannot make — the registers and the ADRs live beside
        # these and are history.
        live = [
            REPO / "DESIGN.md",
            REPO / "README.md",
            REPO / "AGENTS.md",
            REPO / "docs/MANIFEST.md",
            REPO / "docs/TOOLCHAIN.md",
        ]
        return [path for path in live if path.is_file()]

    def test_the_contract_documents_are_found(self) -> None:
        names = {path.name for path in self.documents()}
        self.assertIn("DESIGN.md", names)
        self.assertIn("MANIFEST.md", names)
        self.assertIn("TOOLCHAIN.md", names)

    def test_every_fleet_count_is_the_one_the_registry_finds(self) -> None:
        projects, _ = load_projects(DEFAULT_SITE)
        if not projects:
            self.skipTest(
                f"no git repository under {DEFAULT_SITE}/wp-content — the claim "
                "is about a fleet that is not on this machine"
            )
        expected = len(projects)
        found = 0
        for path in self.documents():
            text = path.read_text(encoding="utf-8")
            for match in self.CLAIM.finditer(text):
                found += 1
                number = next(group for group in match.groups() if group)
                line = text.count("\n", 0, match.start()) + 1
                with self.subTest(file=path.name, line=line):
                    value = int(number) if number.isdigit() else count_word(number)
                    self.assertEqual(
                        value,
                        expected,
                        f"{path.name}:{line} says {number!r} of a fleet that "
                        f"harness/registry.py finds as {expected}",
                    )
        self.assertTrue(
            found,
            "no live document states the fleet size, so this guard checks nothing "
            "— either the documents stopped saying it, or the pattern stopped "
            "seeing it",
        )
