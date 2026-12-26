# A long investigation

For a bug that will not be fixed in one sitting: an intermittent crash, a hang
under load, a soak result. The aim is that any new session, with any model, can
continue from files, and that nobody pays a model to watch a loop.

## 1. The case file

One file per bug, under the task ledger (`run/tasks/`, never tracked: an
unfixed crash is not public). Write it before the first guess and update it
after every result.

```
Symptom     what was seen, where, how often; the stack or log line of the
            original failure, verbatim
Build       commit, configure options, arch, libc, compiler flags
Repro       one command, and its rate: "3 of 40 runs"
Signature   what a reproduced failure must look like to count
Ruled out   hypothesis, and the run that refuted it
Next        the one next step
```

**Signature** is the line that is easiest to skip and costs the most. A load test
that crashes the server has reproduced *a* crash. It is *the* crash only when the
stack, or the trigger, matches the symptom. With a symptom as vague as "the
server process died under load", two different bugs can both fit, and a session
can fix the wrong one and report success.

## 2. Reproduce with a loop, not by hand

```bash
tools/repro-loop.py -n 50 --stop-after 3 --binary src/build/sbin/unitd \
    -- python3 /path/to/repro.py
```

The reproducer starts its own `unitd` with its state, socket and log in
`$REPRO_DIR`, and stops it. The loop keeps only the failed runs: output, cores,
gdb stacks, and `summary.json` with the failures grouped by signature. Start it
in `tmux` (see `docs/tmux.md` of the harness) and read the summary when it
ends.

For cores:

- Run the reproducer as an ordinary user. A `unitd` started as root drops the
  router to another user, and the kernel then writes no core unless
  `fs.suid_dumpable` allows it. Do not change that on a shared host;
  `--user root --group root` for `unitd` is the other way, on a test box only.
- When `/proc/sys/kernel/core_pattern` is a pipe, the core is not in the run
  directory. With apport (Ubuntu) and `--binary`, the loop copies the new cores
  of that binary from `/var/lib/apport/coredump`. apport keeps only 5 cores for
  each user and removes the oldest, and `systemd-tmpfiles` removes them after 3
  days: copy a core you need out of that directory at once. The loop copies the
  cores that are already there to `earlier-cores/` before its first run.
  `--core-dir` names another directory with apport file names. With
  systemd-coredump the loop collects nothing: read the cores with
  `coredumpctl`.
- A hang has no core. With `--binary`, the loop takes `thread apply all bt` of
  every process of the run before it kills them. Ubuntu forbids that to a normal
  user (`kernel.yama.ptrace_scope` 1). The loop then ends the run with SIGABRT
  and reads the cores, which needs one of the two core paths above. Do not
  change the sysctl on a shared host.

## 3. Change one thing, measure with the same loop

State the hypothesis so that one run can refute it. Prove the fix with the same
command and the same count of runs as the failure: "3 of 10 before, 0 of 10
after". For a rare failure, run long enough that 0 means something: at a rate of
1 in 20, ten clean runs happen by chance 60% of the time.

## 4. When to change the reader

Two refuted hypotheses, or a day without a reproduction: give the case file to a
fresh session (stronger model or higher effort) and do not tell it your theory.

Model and effort: one comparison (Claude Opus 5.6, `low` against `medium`, one
run each, one intermittent crash) ended with the same root cause, the same
rate before and after, and about the same time and tokens. That is no reason to
start above `medium`, and too little to prefer `low`.
