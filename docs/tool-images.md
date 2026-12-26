# Tool images

Container images with the same tools for agents, for CI and for the build host.
The Ubuntu ones come from [`ci/Dockerfile.tools`](../ci/Dockerfile.tools), the musl
ones from [`ci/Dockerfile.tools.alpine`](../ci/Dockerfile.tools.alpine). Each image
is a layer on another, so a host stores what they share once.
State: built and checked by the `images` workflow, not published, and no other CI
job uses them yet.

| Image | On top of | For | Unpacked | Download |
|---|---|---|---|---|
| `tools` | Ubuntu 26.04 | freeunit-model tests, `make tools-test`, shell and ast-grep gates, docs checks | about 0.4 GB | 117 MB |
| `model` | `tools` | the TLA+ models: Java 25 and TLC `7c00e6c` in `$TLA2TOOLS` | about 0.6 GB | 207 MB |
| `build` | `tools` | unitd, its C tests, the Python, Perl and PHP modules, gates G1 to G7; ccache and sccache 0.23.0 | about 2.2 GB | 709 MB |
| `debug` | `build` | gdb, valgrind, strace; libFuzzer comes with clang in `build` | about 2.4 GB | 754 MB |
| `bench` | `tools` | oha, wrk, h2load, ab, perf; no compiler | about 0.5 GB | 138 MB |
| `full` | `debug` | everything above but TLC, plus Go, Node, Java, Ruby and Rust for `wasm32-wasip1` and `wasip2` | about 3.7 GB | 1.15 GB |

The sizes are from x86-64 builds of the Ubuntu images, `tools` and `model` on
2026-12-22, the others on 2026-12-26.

Alpine 3.25.1 has `tools`, `build`, `debug`, `bench` and `full`, without TLC. To
download: `tools` 66 MB, `build` 605 MB, `debug` 653 MB, `bench` 147 MB, `full`
1.14 GB (x86-64, 2026-12-26). Its compilers are Alpine's: Rust 1.100, not 1.95, and
`full` takes Rust for WebAssembly from the `rust-wasm` package. `ast-grep-cli` and,
on arm64, `tree-sitter` have no wheel for musl, so the first build compiles them,
which takes some minutes.

Main versions: gcc 15.2, clang 21.1, Rust 1.95.0, Python 3.14, PHP 8.5, shellcheck
0.11.0, ast-grep 0.45.3. The Ubuntu packages move with each build of the image; the
base image, the Python tools and Rust are pinned. TLC is built from source at its
pinned commit, because its v1.8.0 release jar is replaced from time to time.

## Why Ubuntu

FreeUnit's CI runs on `ubuntu-26.04`. The same distribution release in the image
gives an agent the compilers CI has. The Alpine and Debian images stay for what they
are for: [`ci/Dockerfile.alpine`](../ci/Dockerfile.alpine) for musl,
[`ci/Dockerfile.dev`](../ci/Dockerfile.dev) for `make ci-local` and the clang-ast
plugin. A container shares only the kernel with its host, so these images also run on
an Alpine build host.

## Build and check

```sh
for t in tools model build debug bench full; do
    docker build --target "$t" -t "fu-$t" -f ci/Dockerfile.tools ci
done
ci/check-tool-images.sh          # or: ci/check-tool-images.sh tools

# musl; there is no model image
for t in tools build debug bench full; do
    docker build --target "$t" -t "fua-$t" -f ci/Dockerfile.tools.alpine ci
done
PREFIX=fua- ci/check-tool-images.sh tools build debug bench full
```

The check runs real work without network: the freeunit-model tests, the lint gates,
three TLC models with known state counts, a unitd build with its C tests, a second
build that must hit ccache, and the three language modules. The `images` workflow
does both steps on amd64 and arm64.

## Run

Mount the checkout at `/src`, always:

```sh
docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/src" fu-tools \
    python3 -m pytest -q

docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/src" \
    -v fu-ccache:/cache/ccache fu-build \
    sh -c './configure --openssl --tests && make -j"$(nproc)" unitd tests'
```

- **One path.** cargo reuses its results only when the real path of the tree stays
  the same. A bind mount at `/src` gives that for any checkout. A symlink does not:
  make resolves it.
- **A throwaway checkout.** `./configure` rewrites the root `Makefile` and `build/`
  of the tree it runs in, in a container too.
- **ccache** covers C and C++ only. Its limit is 500 MB (`CCACHE_MAXSIZE`).
- **sccache** covers Rust, and only when asked: `-e RUSTC_WRAPPER=sccache -v
  fu-sccache:/cache/sccache`, limit 2 GB. It finds a crate only under the same path,
  see [perf/bench-slot.md](perf/bench-slot.md). `target/` stays in the checkout.
- **perf** in `bench` and `full` needs `--cap-add PERFMON`; gdb and strace need
  `--cap-add SYS_PTRACE` on some hosts.
- **A measurement in a container** goes through `tools/bench_slot.py`: label the
  container `fu-bench-job=$BENCH_JOB`, so that the clean-up removes it.
  One measurement, x86-64, 4 cores, `--openssl --tests --otel`: 69 s for the first
  build, 14 s for the second with ccache and the cargo `target/` kept.
- **Your own uid** keeps root-owned files out of the checkout. The pytest suite of
  FreeUnit is different: its isolation and user tests need root, and some need
  `--privileged`. Some harness tests need the opposite and fail as root.
- **Release checks** start from a clean tree and mount no cache.

## What is not in them

- Java, Ruby, Go, Node and WebAssembly toolchains are only in `full`, one version of
  each. CI tests several versions, and that matrix stays in the workflows.
- The OpenSSL 3.5, njs and wasmtime builds that `build-test.yml` caches.
- The several Python versions of the freeunit-model CI matrix.
- Any build of FreeUnit.

## Tags, when they are published

A proposal; nothing is published yet.

- The images hold tools and belong to no FreeUnit release. Tag them
  by build date, for example `2026-12-22`. CI pins the digest, so a new image reaches
  CI only through a pull request.
- An image that contains freeunit-model itself takes the version of the model, for
  example `1.37.4-model.2`. That scheme is in the freeunit-model repository.
