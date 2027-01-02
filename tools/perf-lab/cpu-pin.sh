#!/bin/sh
# cpu-pin.sh -- save, set and restore the CPU power settings for a perf job.
# Runs as root on the perf host, from a copy that only root can write:
#   install -o root -g root -m 755 cpu-pin.sh /usr/local/sbin/fu-cpu-pin
# Never allow it through sudo or doas at a path that the SSH user can write.
# no_turbo exists only with intel_pstate; elsewhere the governor alone is pinned.
# Rules for both: docs/perf/perf-lab.md.
#   sudo -n cpu-pin.sh --check   check root and sysfs paths, change nothing
#   sudo -n cpu-pin.sh           save, set performance/no_turbo=1, print
#                                "ready", wait for EOF on stdin, then restore
set -u
CPU_ROOT=/sys/devices/system/cpu
NO_TURBO=$CPU_ROOT/intel_pstate/no_turbo
say() { printf 'cpu-pin: %s\n' "$*" >&2; }
die() { say "$1"; exit 1; }

if [ "${1:-}" = "--check" ]; then
    [ "$(id -u)" = 0 ] || die "must run as root"
    found=0
    for d in "$CPU_ROOT"/cpu[0-9]*; do
        [ -d "$d/cpufreq" ] || continue
        [ -r "$d/cpufreq/scaling_governor" ] && [ -w "$d/cpufreq/scaling_governor" ] \
            || die "scaling_governor is not writable: $d"
        found=1
    done
    [ "$found" = 1 ] || die "no cpufreq sysfs under $CPU_ROOT"
    [ ! -e "$NO_TURBO" ] || [ -w "$NO_TURBO" ] || die "no_turbo is not writable: $NO_TURBO"
    exit 0
fi

[ "${1:-}" = "" ] || die "unknown argument: $1"
[ "$(id -u)" = 0 ] || die "must run as root (use sudo -n)"
STATE=$(mktemp -d "${TMPDIR:-/tmp}/cpu-pin.XXXXXX") || die "mktemp failed"
RESTORED=0
RESTORE_FAILED=0

# shellcheck disable=SC2329  # called by the EXIT/signal traps
restore() {
    [ "$RESTORED" = 1 ] && return 0
    RESTORED=1
    trap '' HUP INT QUIT TERM  # a second signal must not cut the restore short
    if [ -d "$STATE/cpu" ]; then
        for p in "$STATE"/cpu/*.path; do
            [ -f "$p" ] || continue
            b=${p%.path}
            d=$(cat "$p") || continue
            if [ -f "$b.gov" ]; then
                cat "$b.gov" > "$d/cpufreq/scaling_governor" 2>/dev/null \
                    || { say "cannot restore governor: $d"; RESTORE_FAILED=1; }
            fi
            if [ -f "$b.epp" ]; then
                cat "$b.epp" > "$d/cpufreq/energy_performance_preference" 2>/dev/null \
                    || { say "cannot restore EPP: $d"; RESTORE_FAILED=1; }
            fi
        done
    fi
    if [ -f "$STATE/no_turbo" ]; then
        cat "$STATE/no_turbo" > "$NO_TURBO" 2>/dev/null \
            || { say "cannot restore no_turbo"; RESTORE_FAILED=1; }
    fi
    rm -rf "$STATE"
    if [ "$RESTORE_FAILED" = 1 ]; then
        say "restore failed"
        exit 1
    fi
}
trap restore EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 131' QUIT
trap 'exit 143' TERM

mkdir "$STATE/cpu" || die "cannot create state directory"
i=0
found=0
for d in "$CPU_ROOT"/cpu[0-9]*; do
    [ -d "$d/cpufreq" ] || continue
    found=1
    i=$((i + 1))
    printf '%s\n' "$d" > "$STATE/cpu/$i.path"
    cat "$d/cpufreq/scaling_governor" > "$STATE/cpu/$i.gov" \
        || die "cannot read governor: $d"
    if [ -r "$d/cpufreq/energy_performance_preference" ]; then
        cat "$d/cpufreq/energy_performance_preference" > "$STATE/cpu/$i.epp" \
            || die "cannot read EPP: $d"
    fi
done
[ "$found" = 1 ] || die "no cpufreq sysfs under $CPU_ROOT"
if [ -e "$NO_TURBO" ]; then
    cat "$NO_TURBO" > "$STATE/no_turbo" || die "cannot save no_turbo"
fi

for p in "$STATE"/cpu/*.path; do
    [ -f "$p" ] || continue
    b=${p%.path}
    d=$(cat "$p")
    printf '%s\n' performance > "$d/cpufreq/scaling_governor" \
        || die "cannot set performance governor: $d"
done
if [ -e "$NO_TURBO" ]; then
    printf '%s\n' 1 > "$NO_TURBO" || die "cannot set no_turbo=1"
else
    say "no $NO_TURBO: turbo stays as it is"
fi

printf 'ready\n'
while IFS= read -r _line || [ -n "$_line" ]; do
    :
done
exit 0
