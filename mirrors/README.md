# mirrors/

Large upstream documentation mirrors, moved here out of the project repos
(DESIGN section 8).

These are **lookup-only**. An agent that opens a 2 MB mirror has destroyed its
own context, which is exactly why they are not in the projects any more.

Populated in the next step, by porting `build_docs_library_consolidated.py` and
`build_style_guide_consolidated.py` out of `updatronix/.agents/scripts/` and
giving them tests. Until then they still live in that repository.

Planned interface:

```bash
./bin/harness docs find "<query>"     # ranked excerpts with line references
```

Not versioned yet: the current copies total 3.3 MB and are regenerable from
upstream. They land here once the rebuild is tested.
