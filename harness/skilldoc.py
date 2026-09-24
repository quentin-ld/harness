"""Parse, validate and re-emit the skill document format.

One format, two homes. `.agents/skills/` is the canonical, agent-agnostic copy
committed in a project; `.reasonix/skills/` is what Reasonix actually loads. The
two are close enough that the transform is nearly an identity, which is exactly
why it needs to be a tested module rather than a copy-paste step: a "nearly
identity" transform that is wrong is a silent one.

The format, verified against the working skills in `~/seo-local-factory`:

    ---
    name: some-skill
    description: What it does, and when to reach for it. Use when ...
    ---

    # Body

    Optional `references/*.md` files next to `SKILL.md`, loaded on demand.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*\r?\n?", re.DOTALL)
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
BLOCK_SCALARS = (">", ">-", ">+", "|", "|-", "|+")

# A description is what the agent reads to decide whether to load a skill, so a
# bloated one costs tokens on every single turn. The real installed skills run
# from 70 to 900 characters; past that it has stopped being a trigger sentence.
DESCRIPTION_WARN = 400
DESCRIPTION_MAX = 1024

# There is deliberately no "the description must contain a trigger phrase"
# check. One was written and removed: it fired on all fourteen skills of
# updatronix and updatronix-pro, including descriptions that plainly do state a
# trigger ("Start every change here", "Use after thread rotation"). Widening
# the phrase list until it stopped firing would have produced a check that
# matches everything and therefore means nothing. A gate that cries on all
# input is noise wearing the costume of rigour.
#
# What is checkable is checked instead: the identifier, the folder agreement,
# the length, the body, and — across a project — whether two skills claim the
# same trigger sentence, which genuinely does make routing ambiguous.


class SkillDocError(Exception):
    """Raised when a skill document cannot be parsed or is not emit-able."""


@dataclass(frozen=True)
class Problem:
    level: str  # "error" | "warn"
    message: str


@dataclass(frozen=True)
class SkillDoc:
    name: str
    description: str
    body: str
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def title(self) -> str:
        """The first level-1 heading in the body, if there is one."""
        for line in self.body.splitlines():
            if line.startswith("# "):
                return line[2:].strip()
        return self.name

    @classmethod
    def parse(cls, text: str, *, fallback_name: str = "") -> "SkillDoc":
        block, body = _split_frontmatter(text)
        if block is None:
            raise SkillDocError("no YAML frontmatter block")

        data = _parse_frontmatter(block)
        name = str(data.pop("name", "") or "").strip()
        description = str(data.pop("description", "") or "").strip()

        if not name:
            if not fallback_name:
                raise SkillDocError("frontmatter has no 'name'")
            name = fallback_name
        if not description:
            raise SkillDocError("frontmatter has no 'description'")

        return cls(
            name=name,
            description=" ".join(description.split()),
            body=body.strip("\n"),
            extra=data,
        )

    def render(self) -> str:
        """Emit the canonical form.

        `name` and `description` are always written as single logical lines.
        The description is quoted only when YAML would otherwise misread it,
        matching the style of the skills already installed in this fleet.
        """
        lines = ["---", f"name: {self.name}", f"description: {_scalar(self.description)}"]
        for key, value in self.extra.items():
            lines.append(f"{key}: {_scalar(str(value))}")
        lines.append("---")
        return "\n".join(lines) + "\n\n" + self.body + "\n"

    def problems(self, *, folder: str = "") -> list[Problem]:
        """Structural problems the caller decides whether to act on."""
        found: list[Problem] = []

        if not NAME_RE.match(self.name):
            found.append(
                Problem(
                    "error",
                    f"name {self.name!r} is not a valid skill identifier "
                    "(lowercase letters, digits, dot, dash, underscore)",
                )
            )
        if folder and self.name != folder:
            found.append(
                Problem(
                    "error",
                    f"frontmatter name {self.name!r} does not match folder {folder!r}; "
                    "Reasonix resolves the skill by folder and would report the wrong name",
                )
            )
        if len(self.description) > DESCRIPTION_MAX:
            found.append(
                Problem(
                    "error",
                    f"description is {len(self.description)} chars, over the {DESCRIPTION_MAX} limit",
                )
            )
        elif len(self.description) > DESCRIPTION_WARN:
            found.append(
                Problem(
                    "warn",
                    f"description is {len(self.description)} chars; it sits in the "
                    "pinned index of every turn, so it should stay a trigger sentence",
                )
            )
        if not self.body.strip():
            found.append(Problem("error", "body is empty"))
        if "{{" in self.body or "{{" in self.description:
            found.append(Problem("error", "unresolved template token left in the document"))
        return found

    def errors(self, *, folder: str = "") -> list[Problem]:
        return [p for p in self.problems(folder=folder) if p.level == "error"]


def _split_frontmatter(text: str) -> tuple[str | None, str]:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return None, text
    return match.group(1), text[match.end() :]


def _scalar(value: str) -> str:
    """Render a value as a YAML scalar, quoting only when necessary."""
    plain = bool(value) and not value[0] in "!&*?|>%@`\"'#-: " and ": " not in value
    trailing_ok = not value.endswith((":", " ", "\t"))
    if plain and trailing_ok and "\n" not in value and "\t" not in value:
        return value
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _parse_frontmatter(block: str) -> dict[str, Any]:
    """Parse the small YAML subset this format actually uses.

    Deliberately not a YAML implementation: `key: value` plus `>-`/`|` block
    scalars. Anything else is an error rather than a guess, so an unexpected
    construct is caught here instead of producing a mangled skill.
    """
    data: dict[str, Any] = {}
    lines = block.splitlines()
    index = 0

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if not stripped or stripped.startswith("#"):
            index += 1
            continue
        if line[0] in " \t":
            # A continuation line outside a block scalar. Tolerated by YAML for
            # multi-line plain scalars; join it onto the previous key.
            if not data:
                raise SkillDocError(f"indented line before any key: {line!r}")
            previous = list(data)[-1]
            data[previous] = f"{data[previous]} {stripped}"
            index += 1
            continue
        if ":" not in line:
            raise SkillDocError(f"frontmatter line is not 'key: value': {line!r}")

        key, _, raw = line.partition(":")
        key = key.strip()
        raw = raw.strip()

        if raw in BLOCK_SCALARS:
            index += 1
            collected: list[str] = []
            while index < len(lines):
                candidate = lines[index]
                if candidate.strip() and not candidate.startswith((" ", "\t")):
                    break
                collected.append(candidate.strip())
                index += 1
            data[key] = _fold(collected, literal=raw.startswith("|"))
            continue

        data[key] = _unquote(raw)
        index += 1

    return data


def _fold(lines: list[str], *, literal: bool) -> str:
    """Fold a block scalar the way `>` (or `|`) would."""
    if literal:
        return "\n".join(lines).strip()
    text = ""
    for line in lines:
        if not line:
            text = text.rstrip() + "\n"
            continue
        if text and not text.endswith("\n"):
            text += " "
        text += line
    return text.strip()


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    return value
