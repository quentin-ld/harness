# ADR 0031 — the entry point re-enters the runtime once, inside the container

Status: accepted
Relates to: DESIGN.md section 3

## Context

`DESIGN.md` §3 resolves the backend once, and then every backend call goes
through `run` / `run_sh`, each of which crosses into the container on its own.
The ddev CLI costs **0.8–1.3 s per invocation** to schedule a command that takes
about 10 ms, and the *count* is the cost: `doctor` made 16 crossings,
`counterfactual` 15, `lint` 3, `pot` 6.

`detect_backend` has carried the branch that makes this cheap since before this
ADR. With `IS_DDEV_PROJECT` set — which DDEV sets inside the web container — it
returns `host`, and every `run` becomes a direct `exec`:

> Already inside the web container. DDEV sets IS_DDEV_PROJECT there, and it is
> the one reliable signal: `ddev` is on PATH inside the container too, so without
> this check the runtime nests a second `ddev exec`.

It was written so that a composer script calling back into the runner
(`sources/common/merge/composer.scripts.plugin.json` maps `test` to
`bash bin/harness test`) would not nest a second `ddev exec`. It is exercised
today, and `tests/test_runtime.py::test_already_being_inside_the_container_is_detected`
covers it. What was never done is making the **outer** entry point use it.

## Decision

**`main` resolves the backend once; when it is a container and the runtime is on
the outside, the runtime re-invokes itself inside the container, once, with the
argument vector unchanged, and replaces the process.**

- The re-entry is `IS_DDEV_PROJECT=true` plus the `HARNESS_*` knobs the runtime
  reads, forwarded explicitly: `ddev exec` does not carry arbitrary host
  variables into the container, which is the same reason `WP_MULTISITE` is
  forwarded where it is read.
- The inner runtime resolves the backend to `host`, so its `run` and `run_sh`
  are direct `exec` calls and the steps that used to cross become ordinary
  `exec` calls at about 10 ms each.
- Only the container backend re-enters. `local` and `host` are already on the
  right side of the boundary and are untouched.
- The process is **replaced**, not wrapped: the exit status and the
  stdout/stderr split are the inner runtime's own, which is the contract the
  hooks read (`pre-push` reads `|| status=1`, and the runtime's own comment on
  `-q` / `--raw` says the two streams are load-bearing).
- `help` and an empty command are answered outside the container. They cross
  nothing, and requiring DDEV to be running to print the usage text would be a
  regression bought with a speedup.

## Consequences

- The backend is still resolved by the runtime (ADR 0014). It is resolved *once
  per command* rather than once per call; §3 now says so.
- Four output lines legitimately differ, and every one of them is a fact about
  *where* the runtime is running rather than about what it found: the two root
  paths (`root`, `wp root`) and the two backend labels (`backend host`, and the
  `==> tools in the '<backend>' backend` header). Nothing else may differ, and
  that is asserted by diffing two real runs rather than by reading the code.
- A `HARNESS_*` knob read inside the runtime now has to be forwarded at the
  entry point. A knob added later and **not** forwarded would be read as unset
  inside the container while the host still exports it — the failure this list
  exists to prevent. So the list is not trusted: `tests/test_runtime.py` derives
  it from the runtime file itself and fails if the file reads a `HARNESS_*` knob
  that the forward list does not name.
- `bin/harness exec` and the tool passthrough (`php`, `composer`, `wp`, `node`,
  `npm`, `npx`) also re-enter, so they cross once rather than once per call.
- 2.2 is not superseded. It is still what makes `doctor` cheap on the `local`
  and `host` backends, where there is no container to re-enter.

## Proof

Measured on `updatronix` (the fleet's reference project), with a `ddev` shim
first on `PATH` writing every invocation to a log, so the crossings are counted
and not derived:

| | crossings | wall clock |
|---|---|---|
| before Round 2 | 16 | 26.9 s / 25.5 s / 25.9 s |
| after 2.2 | 5 | 11.3 s / 12.4 s / 12.2 s |
| after this ADR | **2** | **8.9 s** |

The two crossings that remain are the backend probe (`ddev exec -- true`, which
§3 needs in order to fall back when DDEV is stopped) and the re-entry itself.

`bin/harness doctor`, before against after, byte for byte:

```
2,3c2,3
< root        /home/quentin/_DDEV/_harness/wp-content/plugins/updatronix
< wp root     /home/quentin/_DDEV/_harness
---
> root        /var/www/html/wp-content/plugins/updatronix
> wp root     /var/www/html
5c5
< backend     ddev
---
> backend     host
10c10
< ==> tools in the 'ddev' backend
---
> ==> tools in the 'host' backend
```

Four lines, and nothing else. Exit status `0` and 0 bytes of stderr on both
sides.

The three obligations that are not about output:

```bash
# argv round-trip, spaces and quotes
$ bin/harness exec printf '[%s]\n' "a b" "it's" 'he"llo' "two  spaces"
[a b]
[it's]
[he"llo]
[two  spaces]

# the inner exit status surfaces unchanged
$ for c in 0 1 7 42; do bin/harness exec bash -c "exit $c"; echo $?; done
0 1 7 42

# one line per knob, read inside the container
$ for k in HARNESS_MUTATION_BASE HARNESS_COVERAGE_TIMEOUT \
           HARNESS_COUNTERFACTUAL_MAX HARNESS_COUNTERFACTUAL_LOCK_WAIT \
           HARNESS_DIST_ARCHIVE HARNESS_ZIP_KEEP WP_MULTISITE; do
    env "$k=probe-value" bin/harness exec printenv "$k"
  done
probe-value   (×7)
$ bin/harness exec printenv HARNESS_ZIP_KEEP; echo $?      # unset stays unset
1
```

## Rejected alternatives

**Batch each command's calls by hand.** That is task 2.2, and it is worth doing
where the entry point cannot help — the `local` and `host` backends have no
container to re-enter, and `doctor` there still pays 12 crossings without it.
But it does not generalise: every new command would have to re-derive its own
batching, and the crossings would come back one command at a time. The entry
point fixes all of them at once because they all go through `run` and `run_sh`.

**Stop probing the backend** (`ddev exec -- true`) to remove the remaining
crossing. That probe is how §3 knows a project's DDEV is *running* rather than
merely configured; without it a stopped DDEV would surface as a failure inside
the container instead of the documented fallback to LocalWP or the host.

**Wrap the inner runtime and post-process its output** (to rewrite the four
differing lines so the two runs are byte-identical). It would hide the one
honest difference — where the runtime is running — behind a filter, and it would
break the rule that the harness reports the truth about the machine it ran on.
The four lines are reported instead.
