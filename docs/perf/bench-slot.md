# One job at a time, inside a disk budget

`tools/bench_slot.py` runs a job on a shared host. It takes the lock of the host, makes room, runs the job, stops what
the job left, deletes its work directory and keeps its results. It is one file and needs only Python 3 and Linux, so a
host, a container or a volunteer's machine can use it without the rest of the harness.

```sh
tools/bench_slot.py --role alpine init --root /srv/bench --quota 15G --floor 10G      # once per host
tools/bench_slot.py --role alpine run --root /srv/bench --owner "issue 1058" --need 2G -- sh build-and-measure.sh
tools/bench_slot.py --role alpine status --root /srv/bench
tools/bench_slot.py --role alpine clean --root /srv/bench                             # list only; --apply deletes
```

## The settings of a host

`init` writes `bench-root.json` into the root. Edit it to add directories that other tools fill:

```json
{
  "quota": "15G",
  "floor": "10G",
  "rules": [
    {"path": "jobs/*", "kind": "result", "days": 14},
    {"path": "trees/*", "kind": "cache"}
  ]
}
```

- A **cache** can be built again. The oldest entries go first, and only as many as the next job needs.
- A **result** goes when it has a file `collected` in it and that file is older than `days`. Without that file it stays
  for ever, and `status` shows it.
- Whatever no rule names is shown as `other` and never deleted. An entry that holds a git checkout, at any depth, is
  never deleted, also when a rule names it. Nothing with a mount point below it is deleted.
- `work` and `.bench-slot-trash` in the root belong to the tool: `init` refuses a directory that already has one, and a
  `work` that the tool did not make is left alone.
- `"claims": "/srv/projects"` is for a host shared with people who use `CLAIMED-*` files: their claim counts as a lock,
  and a job writes one of its own.

## After a crash

The lock names its process and the boot of the host. When that process is gone, the next `run` or `clean --apply` takes
the lock over, stops the processes and labelled containers of the dead job and deletes its work directory. A lock without a process name, for example one made by hand with `mkdir`, is never taken over. The perf lab also removes the lock of a dead shell job, but not of a dead `bench_slot.py` job.

## Caches

Every job works in the same directory, `work` below the root, because the cache of a Rust crate is tied to its path.
Measured in a 4-core x86-64 container on 2026-12-24, module `wasm-wasi-component` with 194 crates:

| build | time |
|---|---|
| no cache | 217 s |
| sccache 0.23.0, same commit and same path | 28 s |
| sccache 0.23.0, same commit, another path | 218 s, no hits |
| sccache 0.7.7, the package of Ubuntu 24.04 | 209 s, it caches nothing |

The old version refuses every crate that is built with `--remap-path-prefix`, and FreeUnit builds all of them so. The
cache of one build takes 260 MB. Set `RUSTC_WRAPPER=sccache` and a cache directory below the root with a limit in
`SCCACHE_CACHE_SIZE`; for C use ccache. A release check builds without a cache.

## A test run that cleans up after itself

```sh
tools/bench_slot.py --role build scratch --root /srv/scratch --owner "PR 1332 under ASan" --save 'asan.*' -- sh asan.sh
```

`scratch` is for a run that measures nothing: tests, sanitizers, a bug repro. It needs no `init`, and runs go in
parallel. On a bench host add `--lock`, so that it does not run beside a measurement.

| place | what | at the end |
|---|---|---|
| `ROOT/slots/N/work` (`$BENCH_WORK`, also `TMPDIR` below it) | sources, builds, temporary files | deleted |
| `ROOT/jobs/JOB/out` (`$BENCH_OUT`) | report and everything that must stay | kept |
| `ROOT/cache` or `--cache DIR` | Go, Cargo, sccache and ccache | kept, shared |

Before it deletes `work`, the tool copies into `out` the `*.log` files (the last 8 MB of each) and what `--save` names,
and from each git checkout the commits that no remote has (`commits.bundle`), the uncommitted changes (`changes.patch`)
and the new files below 1 MB. When a copy fails, `work` stays. `--keep-work` keeps it for a debugger; remove it
yourself when you are done, or that slot is not used again.

Nothing that was there before the run is deleted. A run that was killed with `SIGKILL`, or by a crash of the host,
leaves its `work`; the next run says so and takes another slot.

**Shared caches.** `GOCACHE`, `GOMODCACHE`, `CARGO_HOME`, `CCACHE_DIR` and `SCCACHE_DIR` point below the cache
directory; a variable that the host already sets wins. One directory for all runs is what makes it shared: give
`--cache` the same path in every call, for example `BUILD_CACHE` of the lab env file. sccache is used when it is in
`PATH` or in `ROOT/bin`; without it Rust and wasm builds start cold, because `CARGO_TARGET_DIR` is unset so that build
output goes with the job. C is cached only when the command uses ccache (`CC="ccache clang"`). sccache and ccache stop
at 5 GB each; the Go build cache loses its oldest files above 5 GB. The module caches of Go and Cargo have no limit.

## Limits

- It is no sandbox. It protects from mistakes, not from hostile code.
- The disk limit of a job is the loss of free space on the file system, read once a second. Other writers count too,
  and a very fast job can pass the limit for up to a second. Walking the tree instead would disturb a measurement.
- Files and processes of another user, for example what a container made as root, are reported and stay.
