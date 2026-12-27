# fu-bench: the release benchmarks, run for you

One command for the whole speed check of a release candidate: all cases of
[`release-bench.py`](../release-bench.py), then its soak, then a short summary
in Russian by Claude Haiku through the Claude Agent SDK.

```sh
npm ci
node agent.ts release pr/1138          # speed, then a 2 h soak, then the summary
node agent.ts change BASE HEAD         # one change: Haiku picks at most six cases
sh test.sh                             # no key, no money, no bench host
```

The script measures and judges. The model has no tools, never waits for a
measurement, and only picks case names from a list or words the finished tables.
It cannot change a YES or a NO. Without `ANTHROPIC_API_KEY` everything runs the
same and there is no summary (`change` then measures all cases).

| variable | default | |
|---|---|---|
| `MAX_USD` | 0.10 | cap of the model for one command; the input is cut at 60,000 characters |
| `SOAK_MINUTES` | 120 | 0: no soak. No soak follows a NO or a failed run |
| `RECORD` | | folder for one `fu-bench/1` record per host and run |
| `ROLES` | `run/lab.env` | as `--roles` |
| `REPO` | `.` | git directory that holds both commits of `change` |
| `RETRIES`, `RETRY_SECONDS` | 3, 600 | a busy host (exit 75) |
| `SERVER_CPU`, `LOAD_CPU` | 0, 1 | two physical cores, when 0 and 1 are one |
| `BUSY_PERCENT` | 10 | above it a host is not measured; raise it only for numbers next to other work |

Exit code: 1 NO, 2 the run failed, 75 a host stayed busy, 3 UNKNOWN, 0 YES. A YES
for only some of the roles is UNKNOWN. A soak shorter than 10 minutes is always
UNKNOWN. `change` also exits 0 when the model found nothing to measure; the last
line says so, and it is not a YES.
A YES here does not replace `release-bench.py --check` right before the tag.

The machine that runs it needs ssh to the bench hosts, as `release-bench.py` does.
Nothing starts it by itself.
