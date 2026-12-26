# A benchmark session on a rented machine

`tools/bench-away.py` measures on a machine that is rented by the hour and deleted afterwards. It answers what the
lab boxes cannot: how the router scales past four cores, and whether a release candidate scales as the last release
does.

It never creates, pays for or deletes a machine. Whoever rents one deletes it, with its disks and its IP address.

## The evening before

```sh
cargo install oha --root run/oha --locked
tools/bench-away.py pack --repo src --oha run/oha/bin/oha --out run/away.tar.gz \
    base=1.37.3 head=<candidate> h2base=<commit> h2=<commit>
```

Pack on the system that the machine will have, for example an Ubuntu 24.04 container for an Ubuntu 24.04 server.
With another system or architecture the session builds the trees there; oha must fit in any case. `base` and `head`
are required, `h2base` and `h2` (a tree with `--h2`) are optional. ccache is used when it is installed.

## On the day

```sh
tools/bench-away.py run root@<machine> run/away.tar.gz --hours 5
```

One command copies the bundle, installs the packages, fixes the CPU frequency, measures, and brings the results to
`run/perf-lab/away/`. A lost connection does not end the session: the same command goes on with it. When the time is
nearly over, the stages that are left are skipped. The results come back after a failure too, and their checksum is
compared before you are told to delete the machine. A session that fails before it writes results says so; to start
again, remove `/srv/fu-away` on the machine and run the same command.

`--plan quick` does every stage once with short runs, in about four minutes. Use it for a rehearsal.

## What it measures

Half of the cores run the server, the other half the load, on one machine over loopback. The network card is not
measured. Both copies of `base` are the same program, so their difference is the noise.

The server fills whole L3 caches and NUMA nodes first. Where a cache serves a number of cores that is not a power of
two, the thread counts are whole caches: 1, 3, 6, 12 on a 24-core EPYC with 3 cores in each cache and 6 in each node.

| stage | question | minutes on 64 cores |
|---|---|---|
| `static`, `capp` | requests on kept connections, 1 to 32 router threads | 25 each |
| `conn` | accept: a new connection for each request | 25 |
| `tls`, `tlsnew` | TLS, and a full handshake for each request | 25 each |
| `h2`, `h2-tls` | HTTP/2 with 16 streams; HTTP/1 before and after the split | 25 together |
| `locks` | mutex calls and waits per request | 8 |
| `profile-8`, `profile-32` | where the time goes, and shared cache lines | 5 each |

The minutes are calculated from the number of runs. HTTP/3, PHP and Drupal are not in the kit.

## Checked

Rehearsed on 2026-12-24 over ssh in a clean Ubuntu 24.04 container with 4 virtual cores: the quick plan, a bundle for
another system, and a session that ran out of time. Not checked: a machine with SMT, hardware counters or control of
the CPU frequency, so the `profile` stages have not run there; ARM; more than 4 cores. The placement by
cache and node is tested with made-up topologies only.

The `h2` tree is built with the limit of 1000 requests per connection raised, because oha counts the streams that are
open at that moment as errors.
