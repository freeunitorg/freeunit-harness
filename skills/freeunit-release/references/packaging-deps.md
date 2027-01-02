# Distro packaging dependencies

Verified 2026-08-28 on the build host, distro-validating `master` at `e21bc5bc` plus
PR #226, in pinned `--platform linux/amd64` containers (Alpine and Debian).
Evidence: the `validate-226` run directory on the build host. **The build host's
root filesystem fills up during container builds — `df` before starting
another one, not after it fails.**

## `--otel` needs a newer rustc than most distros ship

**The constraint, stated so it survives version churn:** `--otel` compiles
`src/otel`, whose MSRV floor is the highest `rust-version` among its *locked*
dependencies — today that is `tonic` (pulled in transitively via `tonic-prost`
and `tonic-types`). Never quote a remembered number; read it from the lock:

```sh
cargo metadata --format-version 1 --locked --manifest-path src/otel/Cargo.toml \
  | python3 -c "import json,sys; p=[x for x in json.load(sys.stdin)['packages'] if x.get('rust_version')]; \
p.sort(key=lambda x:[int(n) for n in x['rust_version'].split('.')]); \
print('\n'.join(f\"{x['name']} {x['version']} -> {x['rust_version']}\" for x in p[-5:]))"
```

**The floor is per-crate, and `src/otel` is not the highest one.** On
2027-01-02: `src/otel` = **1.88** (`tonic` 0.14.10), `tools/unitctl` = **1.95**
(`sysinfo` 0.40.5). They diverge because nothing builds both — the packaged daemon
(Docker images, `.deb`) never compiles `unitctl`, which is built only by
`.github/workflows/unitctl.yml`. So a
toolchain pin chosen for the daemon says nothing about whether `unitctl`
still compiles; check each crate separately.

When the toolchain is below that floor, cargo says so precisely — this is what
a too-old distro rustc looks like, it is *not* a musl/Alpine or glibc problem:

```
rustc 1.87.0 is not supported by the following packages:
  tonic@0.14.6 requires rustc 1.88
```

Two ways to fix it, in order of preference:

1. Install a current toolchain via `rustup` in the build environment instead
   of relying on the distro's `rustc` package. This is what the repo already
   does for `.deb`s (`.github/workflows/build-deb.yml` and
   `pkg/deb/build-local.sh` both read the release from `rust-toolchain.toml`).
2. `cargo update tonic --precise <an older, compatible version>` — changes
   `Cargo.lock`, needs review before landing.

### What each distro actually ships (checked 2026-08-29 — re-check, don't trust)

| Toolchain source | rustc | Clears a 1.88 floor? |
|---|---|---|
| Rust upstream stable | 1.98.0 (2026-08-20; next 1.99.0 on 2026-10-01) | yes |
| Alpine 3.22 (`main/rust`) | 1.87.0-r1 | **no** |
| Alpine 3.24 (`main/rust`) | 1.96.1-r0 | yes |
| Alpine edge (`main/rust`) | 1.97.0-r0 | yes |
| Debian bookworm (`rustc`) | 1.63.0+dfsg1-2 | **no** |
| Debian trixie (`rustc`) | 1.85.0+dfsg3-1 | **no** |
| Debian bookworm-backports | 1.94.1+dfsg1-1~bpo13+3 | yes |
| Debian sid/testing | 1.95.0+dfsg1-2 | yes |
| Ubuntu 24.04 noble (`rustc`) | 1.75.0+dfsg0ubuntu1-0ubuntu7.4 | **no** |

Sources: <https://pkgs.alpinelinux.org/packages?name=rust>,
<https://packages.debian.org/{bookworm,trixie}/rustc>,
<https://tracker.debian.org/pkg/rustc>, <https://releases.rs/>.

**Rust has no LTS and no EOL in the distro sense**: a new stable ships every
six weeks and only the newest stable is supported upstream — there are no
maintained older branches and no backports. (`endoflife.date/api/rust.json`
sets each cycle's `eol` to the *next* release's date, i.e. "superseded", not
"security-dead".) So there is nothing to add to `EOL.md`'s OS/runtime
matrices for Rust itself; the only durable fact is the MSRV floor, which is a
property of `Cargo.lock`, not of a calendar.

**Alpine ≥ 3.24 needs no rustup (verified 2026-08-28 on the build host, pinned
linux/amd64, `alpine:3.24` = 3.24.1):** distro `rust`/`cargo` are 1.96.1-r0,
above the floor; `./configure --openssl --otel && make` on master `defd7e26`
builds clean. So for Alpine the fix is "build on ≥ 3.24", not a `Cargo.lock`
change. Runtime deps on 3.24: libssl3, libcrypto3 (3.5.8), pcre2 (10.47),
libgcc (15.2), musl — same shape as 3.22 plus nothing new.

**Debian is not exempt.** Both bookworm (1.63) and trixie (1.85) ship a rustc
*below* the floor, so a Debian `--otel` build only succeeds because the repo
installs a pinned rustup toolchain and puts it ahead of the apt one on `PATH`.
Do not read a green `.deb` build as "Debian's rustc is new enough".

### On each new Rust stable release, re-run this inventory

```sh
rg -n -i 'rustc|rust 1\.|1\.[89][0-9]|rustup|tonic' "$HARNESS_ROOT" --glob '!.git' -l
rg -n 'rust-version|MSRV|rustc [0-9]|RUST_VERSION|RUST_TOOLCHAIN' \
   "$UNIT_SRC"/{src/otel,tools/unitctl,pkg,.github,auto,EOL.md,docs} --glob '!*.lock'
```

Then refresh the table above. The server repo has one pin, `channel` in
`rust-toolchain.toml` (1.101.0 on 2027-01-02); `tools/bump-rust.sh X.Y.Z` moves it and
its copies, and `.github/scripts/check-version.sh` checks that they agree.

## Runtime package dependencies

| Distro | Always needed | New with `--otel` |
|---|---|---|
| Debian bookworm | `libssl3`, `libpcre2-8-0` | — |
| Alpine 3.22 / 3.24 | `pcre2`, `libgcc` | `libgcc` |

`libgcc` is not a general Alpine runtime dependency for this daemon — it is
pulled in specifically by an `--otel` build. The Rust staticlib
(`src/otel/`) references `_Unwind_*` symbols, and without `libgcc` present at
runtime that surfaces as 20+ dynamic-linker relocation errors, not a clean
"library not found."

## The otel exporter has no TLS — the collector endpoint must be plain `http://`

`src/otel/Cargo.toml` links no TLS stack at all, by design (comment in that
file, verified by reading it directly):

> No TLS stack is linked (reqwest 0.13 dropped the ring rustls provider;
> rustls would pull aws-lc-sys and native-tls would link a second OpenSSL
> into this staticlib), so both transports are plaintext — the endpoint must
> be plain `http://` (h2c for grpc).

This is true for both the HTTP and gRPC OTLP transports — there is no build
flag that adds TLS back. Document any `--otel` telemetry endpoint as
`http://`, never `https://`; a TLS collector URL will not work regardless of
distro.

## A new Rust stable cannot break this repo through lints — and that is load-bearing

Verified 2026-08-29 by grepping every `.rs`, `.toml`, `.yml` and `.sh` in the
repo: there is **no `#![deny(warnings)]`, no `#![forbid]`, no `-D warnings`, no
`RUSTFLAGS` lint setting, and no `cargo clippy` step in any workflow.** The only
attribute of that family is an `#![allow(...)]` in `unit-openapi/src/lib.rs`.

This is the reason a Rust stable bump is a non-event here, and it is worth
stating explicitly at tag time rather than re-deriving it: clippy gains lints
every release, and in a repo with a lint gate that is exactly how a new compiler
breaks a green build. Here the new lints fire into nothing.

Two consequences, in opposite directions:

- **For a release decision:** "new Rust stable is out" does not, by itself,
  threaten the tag. Check that the crates *compile* on it; do not spend time
  hunting for lint regressions that have nowhere to land.
- **For the backlog:** the debt accrues invisibly. Running `cargo clippy
  --all-targets -- -D warnings` on 1.98 fires 11 lints in `src/otel`, 2 in
  `test/fake_otlp`, 3 in `pkg/eol` — and **none of them are new in 1.98**; each
  was checked against clippy's changelog and has existed for several releases.
  Nine of the eleven are `missing_safety_doc` on otel's `pub unsafe extern "C"`
  FFI surface. So whenever clippy is switched on in CI, it has to land with the
  backlog fixed or explicitly allowed *in the same change*, or the first run can
  never be green.

Do not report a clippy failure on a new toolchain as a regression without
checking the lint's introduction version first. The default assumption should be
"pre-existing debt, newly measured", because that is what it has been every time
so far.

## One Rust release, and what still floats

Since `82c5c83` (2026-12-31) `rust-toolchain.toml` in the root of the server repo names
the one Rust release. CI installs it with `rustup toolchain install`, the `.deb` builds
and the Docker images read it, and rustup obeys it for every `cargo` run inside the
tree. These places do not name it:

| Floats | Where | What it builds |
|---|---|---|
| `rustup update stable` | `.github/workflows/unitctl.yml`, `audit.yml` | installs stable; `cargo` in the tree should still use the pin (read from the files, not run) |
| bare `curl sh.rustup.rs \| sh -s -- -y`, no `--default-toolchain` | `build-test.yml`, wasm-wasi-component leg | the wasm component; same remark |
| `FROM rust:slim-trixie` | `tools/unitctl/Dockerfile` | not wired into CI; a local packaging landmine |

## Every crate declares `rust-version`

Each `Cargo.toml` has a `rust-version`: 1.88 in `src/otel`, 1.95 in
`src/wasm-wasi-component`, `unitctl` and `unit-client-rs`, 1.86 in `unit-openapi`. `.github/workflows/rust-version.yml`
checks the floors. The `--otel` build (`RUST_LOCKED` in `auto/make`), the
wasm-wasi-component module and `tools/unitctl/GNUmakefile` pass `--locked`, so a
`Cargo.toml` edit without a lock update fails.
