#!/bin/sh
# bench-friend.sh -- the plan of tools/bench-away.py on your own machine, in a
# throwaway Docker container. For somebody who lends a machine with many cores:
# no ssh, no keys, no account, and nothing on the machine is changed. It needs
# Docker (Linux, WSL2 or Docker Desktop, x86_64 or aarch64) and the internet.
#
#   sh tools/bench-friend.sh quick   rehearsal, a few minutes
#   sh tools/bench-friend.sh         the full plan, about two hours on 16-20 cores
#
# It builds two revisions of the public server, BASE and HEAD, measures them,
# and writes one file to OUT (./fu-bench-result). Send that file back; it holds the
# numbers, the logs, the kernel version and the CPU layout (lscpu).
#
# Environment: BASE (refs/tags/1.37.3), HEAD (refs/pull/1138/head, the 1.37.4
# candidate), HOURS (5: stages that do not fit are skipped), OUT
# (./fu-bench-result).
#
# The container is not privileged, so bench-away cannot fix the CPU frequency.
# The perf stages are left out (--no-profile). The two copies
# of BASE show the noise. Details: docs/perf/bench-friend.md.
set -eu

IMAGE=${IMAGE:-ubuntu:24.04}
OHA_VERSION=v1.17.0
BASE=${BASE:-refs/tags/1.37.3}
HEAD=${HEAD:-refs/pull/1138/head}
HOURS=${HOURS:-5}

die() { printf '%s\n' "bench-friend: $*" >&2; exit 1; }

# ---- in the container --------------------------------------------------------

inside() {
    plan=$1
    export DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1
    # Docker's limit is usually high already; this only helps where it is low.
    # shellcheck disable=SC3045  # -n is in dash and busybox
    ulimit -n 65536 2> /dev/null || :
    apt-get -qq update
    apt-get -qq install -y --no-install-recommends ca-certificates curl git python3 \
        gcc make libssl-dev zlib1g-dev libnghttp2-dev > /dev/null

    case $(uname -m) in
        x86_64) arch=amd64 sum=85c6eb98066b8c8bd513b2dd96fafd8f9863249ea653606bae1ca2e3a75c43d2 ;;
        aarch64) arch=arm64 sum=0b360c858f6277a5fca691d38adbd2dbc8c344d049ddf1a12fee8a762351ea24 ;;
        *) die "no oha for $(uname -m)" ;;
    esac
    curl -fsSL -o /tmp/oha "https://github.com/hatoo/oha/releases/download/$OHA_VERSION/oha-linux-$arch"
    printf '%s  /tmp/oha\n' "$sum" | sha256sum -c - > /dev/null || die "oha: wrong checksum"
    chmod 755 /tmp/oha

    git init -q /tmp/unit
    git -C /tmp/unit fetch -q --depth 1 https://github.com/freeunitorg/freeunit.git \
        "+$BASE:refs/bench/base" "+$HEAD:refs/bench/head"

    python3 /harness/tools/bench-away.py pack --repo /tmp/unit --oha /tmp/oha \
        --out /tmp/away.tar.gz base=refs/bench/base head=refs/bench/head

    mkdir -p /srv/fu-away
    tar -xzf /tmp/away.tar.gz -C /srv/fu-away
    code=0
    # --disposable: the "machine" that bench-away may change is this container.
    python3 /srv/fu-away/kit/bench-away.py host --disposable --no-profile --plan "$plan" --hours "$HOURS" || code=$?

    [ -f /srv/fu-away/results.tar.gz ] || die "no results (exit $code)"
    name=fu-bench-$(uname -m)-$(nproc)cpu-$plan-$(date -u +%Y%m%dT%H%M%SZ).tar.gz
    cp /srv/fu-away/results.tar.gz "/out/$name"
    chown "$OWNER" "/out/$name"
    printf '\nbench-friend: send back this file: %s/%s\n' "$SHOWN" "$name"
    [ "$code" -eq 0 ] || printf 'bench-friend: some stages failed (exit %s); send the file anyway\n' "$code"
    return "$code"
}

# ---- on the machine ----------------------------------------------------------

if [ "${1:-}" = --inside ]; then
    inside "$2"
    exit
fi

case ${1:-full} in
    quick|full) plan=${1:-full} ;;
    -h|--help) sed -n '2,/^set -eu$/p' "$0" | sed 's/^# \{0,1\}//; $d'; exit 0 ;;
    *) die "usage: sh tools/bench-friend.sh [quick|full]" ;;
esac
command -v docker > /dev/null || die "Docker is not installed"
docker info > /dev/null 2>&1 || die "Docker does not answer: start it, or add your user to the docker group"
here=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
out=${OUT:-$PWD/fu-bench-result}
mkdir -p "$out"
out=$(CDPATH='' cd -- "$out" && pwd)

exec docker run --rm --init --name fu-bench-friend \
    --shm-size=1g \
    --sysctl net.core.somaxconn=65535 --sysctl "net.ipv4.ip_local_port_range=1024 65535" \
    -e BASE="$BASE" -e HEAD="$HEAD" -e HOURS="$HOURS" -e OWNER="$(id -u):$(id -g)" -e SHOWN="$out" \
    -v "$here:/harness:ro" -v "$out:/out" \
    "$IMAGE" sh /harness/tools/bench-friend.sh --inside "$plan"
