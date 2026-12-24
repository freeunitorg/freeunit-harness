#!/bin/sh
# Test tools/host-pkg/pkg.sh in a throwaway Alpine container. Needs docker; changes nothing on this host.
# Usage: tools/tests/host-pkg/run.sh [IMAGE]   (default alpine:3.22)
set -eu
case "${1:-}" in -h|--help) sed -n '2,3s/^# //p' "$0"; exit 0 ;; esac
tools=$(cd "$(dirname "$0")/../.." && pwd)
exec docker run --rm --init --network none -v "$tools:/t:ro" "${1:-alpine:3.22}" sh /t/tests/host-pkg/inside.sh
