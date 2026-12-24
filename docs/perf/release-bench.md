# The speed check before a release tag

`tools/release-bench.py` answers one question: is the release candidate slower than the last release?

```sh
tools/release-bench.py pr/1138            # measure; about 10 minutes, builds included
tools/release-bench.py --check <commit>   # right before the tag; measures nothing
```

The last line is the answer, and the exit code says the same.

| answer | exit | meaning | what to do |
|---|---|---|---|
| YES | 0 | no case is slower beyond the noise, the candidate did not crash | go on |
| NO | 1 | a case is slower on two passes, or the candidate crashed or failed a case | do not tag; find the commit with `tools/perf-bisect.sh` |
| UNKNOWN | 3 | a case was not measured well enough on any host | read the reasons, run again on quiet hosts |
| | 75 | a host stayed busy | run again later |

## What it measures

The base is the highest release tag below the version of the candidate. Every host builds both with the same flags
and runs three servers: two copies of the last release and the candidate. They take turns on each of 20 cases for 12
rounds. The two copies of the last release show the noise of that host in that hour.

The cases: a 1 KB and a 1 MB static file, PHP, Python WSGI and ASGI, keep-alive and new connections, request bodies of
16 KB and 1 MB, TLS, proxy, and three kinds of WebSocket messages. After them the candidate gets 8 runs of 10
seconds in which the application restarts and the configuration reloads under load.

Not covered: Drupal, Node.js, Java, Go, Ruby, Perl, Wasm, compression, njs, OpenTelemetry, and more than one router
thread. A YES says nothing about them.

## How it decides

The limits and the arithmetic are in `tools/release-bench/judge.py`.

| metric | limit | used |
|---|---|---|
| instructions per request | 1% | main metric where the host has hardware counters |
| CPU time per request | 3% | main metric elsewhere |
| wall time per request | 5% | can only report a slowdown, for example a stall that costs no CPU |

A case is **slower** when its 95% interval is above zero and its median is above the limit. It is **clear** when the
interval excludes a slowdown as large as the limit. Everything that is not clear is measured again with 24 rounds, and
only that second pass counts. One host that clears a case is enough. One host that finds a slowdown is enough for a NO,
because an architecture can regress alone.

The limits come from the series of 1.37.3 against 1.37.4 on 2026-12-24 (two hosts, 20 cases, 12 rounds). The largest
median between two equal builds was 0.6% for instructions, 2.7% for CPU time and 2.5% for wall time. With a slowdown
added to those numbers by hand, the first pass cleared none of the 20 cases at 1.5% on the host with counters, and none
at 3% on the host without them. Smaller slowdowns can pass.

## Setup

In `run/lab.env`:

```sh
RELEASE_BENCH_ROLES="lab alpine"     # one x86 host with counters, one ARM host
LAB_BENCH_IMAGE=freeunit-perf-lab:1  # only where the build needs an image
ALPINE_BENCH_PHP="--config=php-config85 --lib-path=/usr/lib/php85"
```

Every key is explained in `tools/perf-lab/lab.env.example`. `--role local` measures on this machine without ssh, to try
the tool; such a run does not count for `--check`.

The run holds `/tmp/fu-bench.lock` on each host, a directory with an `owner` file, and waits up to an hour for it. Every
other benchmark on these hosts must take the same lock. It then waits until the CPU is at most 10% busy.

## Who starts it

The check is a step of the release, in `skills/freeunit-release/SKILL.md`: run it when the candidate is final, and run
`--check` right before the tag. `--check` compares `src`, `auto` and `configure` with the measured commit. A last commit
that changes only the changelog or the date needs no new run. Any change of the server code does.

| way to start it | for | against |
|---|---|---|
| **a step of the release, with `--check` before the tag** (chosen) | runs once, on the final commit; nothing runs between releases; a skipped run shows at the tag | whoever tags must run `--check` |
| a timer on the machine that has the ssh keys | nobody has to start it | the machine must be awake; a timer that is needed once a month fails unseen; it measures commits that are not final |
| a scheduled cloud task | runs without that machine | cannot reach the hosts by ssh; every run costs tokens |
| GitHub Actions with a runner on the bench hosts | the result shows on the pull request | the repository is public, so a pull request could run foreign code on these hosts |
