# distilled/

Distillation briefs produced by `./bin/harness skills distil <pkg>`.

A brief is **not** a skill. It is the working document: the upstream text, its
quarantine report, and the questions an agent must answer before the content is
allowed anywhere near a project.

Flow:

```bash
./bin/harness skills search "mutation testing"
./bin/harness skills fetch trailofbits/skills/mutation-testing
./bin/harness skills scan  trailofbits/skills/mutation-testing
./bin/harness skills distil trailofbits/skills/mutation-testing
# answer every TODO( ... ), then:
./bin/harness skills promote distilled/mutation-testing.md --agents-dir ../sources/skills
```

`promote` refuses a brief that still contains `TODO(`, so an unfinished
distillation cannot become a skill by accident.

Versioned on purpose: a brief holds a provenance record (upstream URL, sha256,
fetch date) and that is worth keeping even after the skill is written.
