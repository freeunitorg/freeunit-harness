#!/bin/sh
# check-tool-images.sh - run real work in the images of ci/Dockerfile.tools.
#
# Usage: ci/check-tool-images.sh [tools|model|build|debug|bench|full ...]
#   default: all six. The images must exist locally as fu-tools, fu-model and so
#   on; docs/tool-images.md has the build commands. PREFIX changes "fu-", as for
#   the Alpine images, which have no "model".
#
# The checkouts are fresh clones in a temporary directory, so no tree of yours
# is touched. UNIT_GIT and MODEL_GIT select other repositories, for example a
# local path. Every container runs without network.
# Exit: 0 when every check passed, 1 at the first failure.
set -eu

prefix=${PREFIX:-fu-}
UNIT_GIT=${UNIT_GIT:-https://github.com/freeunitorg/freeunit.git}
MODEL_GIT=${MODEL_GIT:-https://github.com/andypost/freeunit-model.git}
harness=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
[ $# -gt 0 ] || set -- tools model build debug bench full

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM

# The caller's uid, so that no file in the clones belongs to root.
in_image() {
    ii_image=$1 ii_src=$2
    shift 2
    docker run --rm --network none -u "$(id -u):$(id -g)" -e HOME=/tmp \
        -v "$ii_src:/src" "$prefix$ii_image" sh -euc "$*"
}

clone() {
    [ -d "$work/$2" ] || git clone -q --depth 1 "$1" "$work/$2"
}

for t in "$@"; do
    echo "==> $t"
    case "$t" in
    tools)
        clone "$MODEL_GIT" model
        clone "$UNIT_GIT" unit
        in_image tools "$work/model" 'python3 -m pytest -q -p no:cacheprovider'
        in_image tools "$harness" 'tools/check-shell.py'
        in_image tools "$work/unit" '
            ast-grep test -c tools/ast-grep/sgconfig.yml >/dev/null
            python3 tools/ast-grep/check_baseline.py
            sh .github/scripts/lint-shell.sh shellcheck
            make -s -C docs check'
        ;;
    model)
        clone "$MODEL_GIT" model
        # The counts are the ones in formal/README.md of freeunit-model.
        # shellcheck disable=SC2016  # expanded in the container
        in_image model "$work/model" '
            tlc() {
                java -cp "$TLA2TOOLS" tlc2.TLC -workers 1 -metadir /tmp/tlc \
                    -config "$1.cfg" "$2.tla" > /tmp/out || { cat /tmp/out; exit 1; }
                grep -q " $3 distinct states found, 0 states left on queue" /tmp/out \
                    || { cat /tmp/out; echo "$1: not $3 states"; exit 1; }
                echo "$1: $3 distinct states"
            }
            cd formal/tla
            tlc FreeUnitIPC FreeUnitIPC 1469
            tlc FreeUnitNNCQ FreeUnitNNCQ 80
            tlc FreeUnitNNCQ_port FreeUnitNNCQ 160'
        ;;
    build)
        clone "$UNIT_GIT" unit
        # shellcheck disable=SC2016  # expanded in the container
        in_image build "$work/unit" '
            compile() {
                rm -rf build Makefile
                ./configure --openssl --tests --zlib --zstd --brotli \
                    ${UNIT_CC_OPT:+--cc-opt="$UNIT_CC_OPT"} >/dev/null
                make -j"$(nproc)" unitd tests > /tmp/make.log 2>&1 \
                    || { tail -n 30 /tmp/make.log; exit 1; }
            }
            compile
            ./build/tests > /tmp/tests.log 2>&1 || { tail -n 30 /tmp/tests.log; exit 1; }
            echo "unitd and build/tests: OK"
            ccache -z >/dev/null
            compile
            hits=$(ccache --print-stats | awk "\$1 == \"direct_cache_hit\" { print \$2 }")
            echo "ccache hits in the second build: $hits"
            [ "$hits" -gt 100 ]
            ./configure python --config=python3-config >/dev/null
            ./configure perl >/dev/null
            ./configure php ${PHP_CONFIG:+--config="$PHP_CONFIG"} \
                ${PHP_LIB_PATH:+--lib-path="$PHP_LIB_PATH"} >/dev/null
            make -j"$(nproc)" python3 perl php > /tmp/make.log 2>&1 \
                || { tail -n 30 /tmp/make.log; exit 1; }
            echo "modules python, perl, php: OK"
            rustc --version
            clang-query --version | head -n 1
            pahole --version
            echo "pub fn f() {}" > /tmp/x.rs
            for i in 1 2; do
                sccache rustc --crate-name x --crate-type lib --emit=link \
                    --out-dir /tmp/rs /tmp/x.rs
            done
            sccache --show-stats | grep -E "^Cache hits +[1-9]"'
        ;;
    debug)
        in_image debug "$harness" '
            gdb -batch -ex run --args /bin/true
            valgrind --error-exitcode=1 -q /bin/true
            strace -o /tmp/strace /bin/true || echo "strace: needs ptrace at run time"
            sccache --version'
        ;;
    bench)
        in_image bench "$harness" '
            oha --version
            h2load --version
            for c in wrk ab perf; do command -v "$c" >/dev/null; done
            perf --version
            if command -v gcc; then echo "bench has a compiler"; exit 1; fi'
        ;;
    full)
        in_image full "$harness" '
            oha --version
            for c in gdb valgrind wrk h2load perf sccache node npm ruby; do
                command -v "$c" >/dev/null || { echo "missing: $c"; exit 1; }
            done
            go version
            javac -version
            echo "pub fn f() {}" > /tmp/x.rs
            for t in wasm32-wasip1 wasm32-wasip2; do
                rustc --target "$t" --crate-type lib --out-dir "/tmp/$t" /tmp/x.rs
                echo "$t: OK"
            done'
        ;;
    *)
        echo "check-tool-images: unknown image: $t" >&2
        exit 1
        ;;
    esac
done
echo "check-tool-images: OK"
