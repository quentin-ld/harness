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
import unittest
from pathlib import Path

from harness import inspect
from harness.registry import DEFAULT_SITE, load_projects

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
}

# `<quantifier> <word> project(s)` — the shape a fleet-count claim has.
#
# The quantifier is required, and it is what separates a claim about the fleet
# from the two sentences a loose pattern matched: "one project at a time, while
# someone was pushing" and "two projects unfinished" are about a part of the
# fleet, not about its size. `all thirteen projects` and `across thirteen
# projects` are the two claims the section makes, and both were `seven` until
# they were corrected.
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
    """

    def test_the_docstring_counts_the_checks_that_run(self) -> None:
        source = (REPO / "harness/inspect.py").read_text(encoding="utf-8")
        docstring = source[: source.index('"""', 3)]
        match = re.search(
            r"\b(" + "|".join(NUMBER_WORDS) + r")\s+checks\b", docstring, re.IGNORECASE
        )
        self.assertIsNotNone(match, "the docstring states no count of its checks")
        self.assertEqual(
            NUMBER_WORDS[match.group(1).lower()],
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
