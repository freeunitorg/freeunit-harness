# A benchmark on a lent machine

`tools/bench-friend.sh` runs the plan of [bench-away.md](bench-away.md) on a machine that belongs to somebody else: a
friend's desktop with many cores. It gives no access to anything of ours, and we get none to the machine. The owner
runs it and sends one file back.

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness
sh tools/bench-friend.sh quick   # rehearsal, a few minutes
sh tools/bench-friend.sh         # the full plan, about two hours on 16 to 20 cores
```

It needs Docker (Linux, WSL2 or Docker Desktop, x86_64 or aarch64), the internet and about 5 GB of free disk.
Everything happens in one `ubuntu:24.04` container that is removed at the end: it fetches `1.37.3` and the 1.37.4
candidate (`refs/pull/1138/head`) from the public repository, builds both, and runs `bench-away.py host`. `BASE`,
`HEAD`, `HOURS` and `OUT` change the defaults. The image stays in Docker: `docker image rm ubuntu:24.04` removes it.

The result is `fu-bench-result/fu-bench-<arch>-<n>cpu-<plan>-<time>.tar.gz`. It holds the numbers, the logs, the
kernel version and the output of `lscpu`.

## What differs from a rented machine

- The container is not privileged. The CPU frequency and boost stay as they are. The script passes `--no-profile`,
  so the `perf` stages do not run. Ask the owner to close other programs, and read every difference against the
  difference between the two copies of the base.
- Half of the cores run the server and half the load. The router thread counts depend on the number of cores and on
  how they share the L3 cache: with one cache for all, 16 cores give 1, 2, 4 and 8, and 20 cores give 1, 2, 4, 8 and 10.
- Docker Desktop measures inside its virtual machine, with the CPUs that its settings give it.
- Not covered: PHP, Python, Drupal, a long run with restarts, the network card.

Keep the result as every other one, see [release-bench.md](release-bench.md#keep-every-result).

## Checked

The `quick` plan ran on 2026-12-26 on 4 virtual cores, x86_64, Linux Docker. Not run: the full plan, more than 4
cores, aarch64, WSL2, Docker Desktop.
