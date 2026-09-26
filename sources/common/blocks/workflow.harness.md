## Harness commands ({{HARNESS_VERSION}})

The canonical entry point is `bin/harness`. It resolves DDEV, then LocalWP,
then the host, so the same command works in every environment:

```bash
bin/harness doctor     # backend, tools, graft, manifest
bin/harness verify     # the pre-push gate
bin/harness pot        # pot + mo + json + php
bin/harness zip        # distributable archive
bin/harness package    # build + pot + zip
bin/harness help       # everything else
```

{{PROJECT_TEST_LAYER}}

Enable the hooks once per clone:

```bash
git config core.hooksPath .githooks
```

The tables in this file describe what each gate runs; `bin/harness` is what
actually runs it. When the two disagree, `bin/harness` wins and this file is
wrong.
