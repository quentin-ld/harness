# ADR 0011 — the generator's suite is `unittest`, and the `pytest` stanza goes

Status: accepted
Relates to: DESIGN.md sections 0, 1 and 9

## Context

`DESIGN.md` §9 says what the repository gives itself:

> - `pytest` suites for every Python module, wired into its own `pre-commit`.

The suite is `unittest`, stdlib only:

```bash
$ head -1 AGENTS.md
$ grep -n "unittest" AGENTS.md
20:| Tests | `python3 -m unittest discover -s tests -t .` |
$ python3 -m unittest discover -s tests -t .
Ran 347 tests in 3.9s
OK
```

Twelve files, 347 cases, no fixture in `pyproject.toml` and no plugin. What
§9 was asking for is the property: every module covered, and the suite wired
into the repository's own `pre-commit`. Both hold — `.githooks/pre-commit` runs
the suite and `sync --check`, and a red suite refuses the commit.

`pyproject.toml` carries the residue of the other reading:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
```

Nothing reads it. `pytest` is not installed, is not in `dependencies` (which is
empty and stays empty), and the hook never calls it.

## Decision

**The generator's suite is `unittest`, on the stdlib. The `pytest` stanza is
removed from `pyproject.toml`.**

The constraint decides it. `DESIGN.md` §0 and §1 say the generator is Python
3.11+ and **stdlib only** — "no dependency may be added without an ADR" — and
`AGENTS.md` repeats it as the hard rule. `unittest` ships with the interpreter;
`pytest` is a dependency. A test framework is exactly the kind of thing the
stdlib-only rule exists to refuse: the suite has to run in a fresh checkout with
nothing installed, because that is the same reason the projects' runtime is
bash.

## Consequences

- `pyproject.toml` loses the two-line stanza, which was the only pytest-shaped
  thing in the repository. `[tool.hatch.build.targets.wheel]` and the script
  entry point are untouched.
- §9's "pytest suites for every Python module" is inaccurate in its first word
  and accurate in its second. This ADR is the reconciliation; `DESIGN.md` is
  frozen and is not edited.
- The suite stays runnable from the command line the hook uses and from the one
  `AGENTS.md` documents, so a contributor never has to learn a second command.

## Proof

```bash
$ python3 -m unittest discover -s tests -t .
Ran 347 tests in 3.9s
OK
$ python3 -c "import tomllib;print(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies'])"
[]
$ python3 -m unittest discover -s tests -t .   # via the hook
$ bash .githooks/pre-commit                     # suite + sync --check, exit 0
```

## Rejected alternatives

**Switch the suite to `pytest`.** It would make §9 literally true and contradict
§0, §1 and `AGENTS.md` in the same breath, and it would mean `pyproject.toml`
gaining a dependency that no ADR has been asked for.

**Keep the stanza "for later".** A configuration for a runner the repository has
decided against is the class of defect this pass is full of: a declaration
nothing compares with its use (`MANIFEST.md` §5). Whoever wants pytest can add
the dependency and the ADR together.
