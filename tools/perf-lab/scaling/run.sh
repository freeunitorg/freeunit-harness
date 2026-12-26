#!/bin/sh
# run.sh -- drive the router-thread scaling kit on the perf box (PERF_HOST) from
# your machine. One stage per call, so a stage can be repeated alone.
#
#   run.sh claim [minutes]       claim the box (perflab-1 claim file, default 240 minutes)
#   run.sh build NAME=REF ...    export each REF of UNIT_REPO and build it as tree NAME
#   run.sh shim                  build mutexshim.so, the lock counter (in LAB_IMAGE, or natively)
#   run.sh sweep TAG             start sweep.sh detached; results in REMOTE_WORKDIR/scaling/results/TAG
#   run.sh locks TAG             the same sweep with LOCKS=1: mutex calls per request, no throughput
#   run.sh profile TAG           profile.sh: perf record, futex count, perf c2c at one point (N, V)
#   run.sh watch TAG [FILE]      wait for DONE and FILE (summary.txt; locks-summary.txt after locks);
#                                exit 5 on FAILED; STOP and exit 3 on a foreign claim
#   run.sh stop TAG              touch the STOP file: the sweep ends before its next run
#   run.sh fetch TAG             copy the results to LAB_RESULTS/scaling/TAG (default run/perf-lab)
#   run.sh release               remove the claim and its holder process
#
# Sweep knobs (environment): VARIANTS (tree names, default master), WORKLOADS
# ("capp static"), NS ("1 2 3", router threads), RUNS (5), DUR (30 s), WARM (3 s),
# CONNS (128), APP_PROCS (4), PAIRS ("b:a,..." for the ratios in summary.txt).
# Lock knobs: LRUNS (2 runs per variant), LDUR (10 s measured window).
# Profile knobs: N (3 router threads, or the core count when it is smaller), V (master),
# WORKLOADS, PERF_SEC (20), C2C_G (0), PROFILE ("record futex c2c"), PERF_EVENT (cycles),
# PREFLIGHT_ONLY (1: only say what perf can measure), PERF_SCOPE (pids: perf -p on the
# kit's processes; cpus: the old system-wide -a -C, opt-in).
#
# The box, its paths, the image and oha come from run/lab.env (tools/lib/env.sh):
# PERF_HOST, SSH_USER, REMOTE_WORKDIR, CLAIM_DIR, LAB_IMAGE, OHA, UNIT_REPO.
# PERF_KERNEL=1 adds --cap-add SYSLOG and -v /sys/kernel/tracing:/sys/kernel/tracing:ro to
# the profile container: kernel symbols and the futex tracepoint, from a rootful docker only.
# NATIVE=1 builds and runs on the box without docker (a box without docker, or a
# run as a normal user). The kit pins its own cpus from the box topology;
# SERVER_CPUS and LOAD_CPUS are not used.
#
# Method, traps and the reading of the results: docs/perf/scaling-kit.md.
set -eu
case ${1:-} in
    -h|--help) sed -n '2,/^set -eu$/p' "$0" | sed 's/^# \{0,1\}//; $d'; exit 0 ;;
esac
case ${1:-} in
    claim|release|build|shim|sweep|locks|profile|stop|watch|fetch) ;;
    *) awk 'NR > 1 { if ($0 == "set -eu") exit; print }' "$0"; exit 2 ;;
esac
HERE=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
HARNESS=$(CDPATH='' cd -- "$HERE/../../.." && pwd)
# shellcheck disable=SC2034  # read by tools/lib/env.sh
LAB_HARNESS=$HARNESS
# shellcheck source=tools/lib/env.sh
. "$HARNESS/tools/lib/env.sh"
# shellcheck disable=SC2119  # no options: the defaults
lab_env_load

die() { printf '%s\n' "run.sh: $*" >&2; exit 1; }
for k in PERF_HOST REMOTE_WORKDIR CLAIM_DIR OHA; do
    eval "[ -n \"\${$k:-}\" ]" || die "$k is not set (run/lab.env, see tools/perf-lab/lab.env.example)"
done
[ "${NATIVE:-0}" = 1 ] || [ -n "${LAB_IMAGE:-}" ] || die "LAB_IMAGE is not set and NATIVE is not 1"
TARGET=${SSH_USER:+$SSH_USER@}$PERF_HOST
RD=$REMOTE_WORKDIR/scaling
LOCAL=${LAB_RESULTS:-$HARNESS/run/perf-lab}/scaling
CLAIM_REC=$LOCAL/.claim
BENCH_LOCK=${BENCH_LOCK:-/tmp/fu-bench.lock}  # the lock of tools/bench_slot.py

rsh() { ssh -o BatchMode=yes "$TARGET" "$@"; }
q() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"; }   # quote for the remote shell

# Other claims on the box, as tools/perf-lab/remote.sh reads them: an empty file
# is a legacy claim, ignored once older than LEGACY_CLAIM_MAX_H hours; a
# perflab-1 claim whose expiry is 10 minutes past and whose pid is gone is stale.
# Prints the names of the live ones. $1 is our own claim file, or empty.
# shellcheck disable=SC2016  # the remote shell expands it
OTHER_CLAIMS='drop_dead_lock() {  # a lock of a dead shell job; bench_slot.py takes over its own (job=)
    [ -d "$1" ] && [ -f "$1/holder" ] || return 0
    [ -n "$(find "$1" -prune -user "$(id -u)")" ] || return 0  # only our own lock: its holder names a container
    [ -e "$1.guard" ] || (umask 0; : > "$1.guard") 2>/dev/null
    [ -r "$1.guard" ] || return 0
    (
        flock -w 10 8 || exit 0
        grep -q "^job=." "$1/holder" && exit 0
        dl_p=$(sed -n "s/^pid=//p" "$1/holder"); dl_s=$(sed -n "s/^start=//p" "$1/holder")
        dl_b=$(sed -n "s/^boot=//p" "$1/holder")
        [ -n "$dl_p" ] && [ -n "$dl_s" ] && [ -n "$dl_b" ] || exit 0
        [ "$dl_b" = "$(cat /proc/sys/kernel/random/boot_id)" ] \
            && [ "$(sed "s/.*) //" "/proc/$dl_p/stat" 2>/dev/null | cut -d" " -f20)" = "$dl_s" ] && exit 0
        dl_c=$(sed -n "s/^container=//p" "$1/holder")
        if [ -n "$dl_c" ]; then  # keep the lock while that container may still measure
            docker rm -f "$dl_c" >/dev/null 2>&1
            dl_l=$(docker ps -aq --filter "name=^$dl_c\$") || exit 0
            [ -z "$dl_l" ] || exit 0
        fi
        mv "$1" "$1.old-$$" 2>/dev/null && rm -rf "$1.old-$$"
    ) 8< "$1.guard"
    return 0
}
other_claims() {
    now=$(date +%s)
    for f in "$CLAIM_DIR"/CLAIMED-*; do
        [ -e "$f" ] || continue
        [ "$f" = "$1" ] && continue
        if [ ! -s "$f" ]; then
            [ $(( (now - $(stat -c %Y "$f")) / 3600 )) -ge "${LEGACY_CLAIM_MAX_H:-72}" ] && continue
        else
            exp=$(sed -n "s/^expires=//p" "$f"); pid=$(sed -n "s/^pid=//p" "$f")
            [ -n "$exp" ] && [ "$now" -gt $((exp + 600)) ] && ! kill -0 "${pid:-0}" 2>/dev/null && continue
        fi
        printf " %s" "${f##*/}"
    done
    l=$BENCH_LOCK  # tools/bench_slot.py
    drop_dead_lock "$l"
    [ -d "$l" ] && { [ -z "$1" ] || ! grep -qxF "claim=$1" "$l/holder" 2>/dev/null; } \
        && printf " %s" "$(cat "$l/owner" 2>/dev/null)"
    :
}'

# A tree name or a tag is one path component of a remote path that build and
# start remove with rm -rf: "../trees" would name the trees directory itself.
check_name() {  # what value
    case $2 in
        ''|.|..|*[!A-Za-z0-9._-]*) die "$1 '$2': use letters, digits, '.', '_' and '-'; not '.' or '..'" ;;
    esac
}

claim_file() { sed -n 's/^claim=//p' "$CLAIM_REC" 2>/dev/null; }

stage_claim() {
    min=${1:-240}
    [ -s "$CLAIM_REC" ] && die "already claimed: $(claim_file) (run.sh release first)"
    claim="$CLAIM_DIR/CLAIMED-perflab-scaling-$(date +%Y%m%dT%H%M%S)"
    out=$(rsh "BENCH_LOCK=$(q "$BENCH_LOCK") CLAIM_DIR=$(q "$CLAIM_DIR") LEGACY_CLAIM_MAX_H=$(q "${LEGACY_CLAIM_MAX_H:-72}") sh -s" <<EOF
set -eu
$OTHER_CLAIMS
mkdir -p "\$CLAIM_DIR"
exec 9> "\$CLAIM_DIR/.perflab.lock"
flock -w 60 9 || { echo "BUSY: the claim lock is held"; exit 75; }
o=\$(other_claims "")
[ -z "\$o" ] || { printf '%s\n' "BUSY: claimed by:\$o"; exit 75; }
mkdir "\$BENCH_LOCK" 2>/dev/null || { echo "BUSY: \$BENCH_LOCK is held"; exit 75; }
# 9>&-: the holder must not inherit the lock. It lives for the whole claim, and
# tools/perf-lab/remote.sh takes the same lock before it reads the claims.
nohup sleep $((min * 60)) >/dev/null 2>&1 9>&- &
pid=\$!
now=\$(date +%s)
printf 'format=perflab-1\nwho=%s\npurpose=scaling kit\nhost=%s\npid=%s\nstarted=%s\nexpires=%s\n' \
    "\$(id -un)@\$(uname -n)" "\$(uname -n)" "\$pid" "\$now" "\$((now + $min * 60))" > $(q "$claim")
echo "scaling kit, \$(id -un)" > "\$BENCH_LOCK/owner"
printf 'pid=%s\nstart=%s\nboot=%s\nowner=scaling kit\nclaim=%s\n' "\$pid" \
    "\$(sed 's/.*) //' /proc/\$pid/stat | cut -d' ' -f20)" \
    "\$(cat /proc/sys/kernel/random/boot_id)" $(q "$claim") > "\$BENCH_LOCK/holder"
echo "pid=\$pid"
EOF
    ) || { printf '%s\n' "$out"; exit 75; }
    mkdir -p "$LOCAL"
    printf 'claim=%s\n%s\n' "$claim" "$out" > "$CLAIM_REC"
    printf '%s\n' "claimed: ${claim##*/} for $min minutes"
}

stage_release() {
    [ -s "$CLAIM_REC" ] || die "no claim record at $CLAIM_REC"
    claim=$(claim_file)
    case $claim in
        "$CLAIM_DIR"/CLAIMED-perflab-scaling-*) ;;
        *) die "$CLAIM_REC names '$claim', not a claim of this kit in $CLAIM_DIR" ;;
    esac
    # The pid and the start come from the claim file on the box, not from the
    # local record. Kill the pid only while it is still the holder: the sleep
    # whose start time is the "started" of the claim, within 2 s (a real holder
    # starts 0 or 1 s before it). After the claim expires, the pid can belong to
    # any process of the box user.
    held=$(rsh "sh -s" <<EOF
f=$(q "$claim")
pid=\$(sed -n 's/^pid=//p' "\$f" 2>/dev/null); started=\$(sed -n 's/^started=//p' "\$f" 2>/dev/null)
case "\$pid\$started" in ''|*[!0-9]*) pid="" ;; esac
if [ -n "\$pid" ] && [ "\$(cat /proc/\$pid/comm 2>/dev/null)" = sleep ]; then
    st=\$(sed 's/.*) //' /proc/\$pid/stat | awk '{ print \$20 }')
    t=\$(( \$(awk '/^btime/ { print \$2 }' /proc/stat) + st / \$(getconf CLK_TCK) ))
    d=\$((t - started))
    if [ "\$d" -ge -2 ] && [ "\$d" -le 2 ] && kill "\$pid" 2>/dev/null; then echo "holder \$pid stopped"; pid=""; fi
fi
[ -z "\$pid" ] || echo "pid \$pid is not the holder; not killed"
rm -f "\$f"
if grep -qxF "claim=\$f" $(q "$BENCH_LOCK/holder") 2>/dev/null; then rm -rf $(q "$BENCH_LOCK"); fi
EOF
    )
    rm -f "$CLAIM_REC"
    printf '%s\n' "released: ${claim##*/}${held:+ ($held)}"
}

push_scripts() {
    rsh "mkdir -p $(q "$RD/scripts") $(q "$RD/trees") $(q "$RD/results")"
    rsync -a "$HERE/lib.sh" "$HERE/sweep.sh" "$HERE/build-tree.sh" "$HERE/capp.c" "$HERE/analyze.py" \
        "$HERE/mutexshim.c" "$HERE/locks.py" "$HERE/profile.sh" "$TARGET:$RD/scripts/"
}

stage_build() {
    [ $# -gt 0 ] || die "usage: run.sh build NAME=REF ..."
    repo=${UNIT_REPO:-${UNIT_SRC:-$HARNESS/src}}
    for nr in "$@"; do   # every name before the first remote command
        v=${nr%%=*}; ref=${nr#*=}
        if [ "$v" = "$nr" ] || [ -z "$v" ] || [ -z "$ref" ]; then die "not NAME=REF: $nr"; fi
        check_name "tree name" "$v"
    done
    push_scripts
    for nr in "$@"; do
        v=${nr%%=*}; ref=${nr#*=}
        sha=$(git -C "$repo" rev-parse --verify "$ref^{commit}") || die "no commit $ref in $repo"
        t=$RD/trees/$v
        if [ "$(rsh "cat $(q "$t/.sha") 2>/dev/null || true")" = "$sha" ] && rsh "test -x $(q "$t/build/lab_capp")"; then
            printf '%s\n' "build: $v is current ($sha)"; continue
        fi
        printf '%s\n' "build: $v = $sha"
        rsh "rm -rf $(q "$t") && mkdir -p $(q "$t")"
        git -C "$repo" archive "$sha" | rsh "tar -x -C $(q "$t")"
        rsh "echo $sha > $(q "$t/.sha")"
        if [ "${NATIVE:-0}" = 1 ]; then
            rsh "SRC=$(q "$t") CAPP=$(q "$RD/scripts/capp.c") LOGDIR=$(q "$t") JOBS=${BUILD_JOBS:-4} sh $(q "$RD/scripts/build-tree.sh")" \
                || die "build of $v failed; logs: $t/conf.log, $t/make.log"
        else
            rsh "docker run --rm --user \$(id -u):\$(id -g) -e JOBS=${BUILD_JOBS:-4} -e LOGDIR=/src \
                -v $(q "$t"):/src -v $(q "$RD/scripts/build-tree.sh"):/build-tree.sh:ro \
                -v $(q "$RD/scripts/capp.c"):/capp.c:ro $(q "$LAB_IMAGE") sh /build-tree.sh" \
                || die "build of $v failed; logs: $t/conf.log, $t/make.log"
        fi
    done
}

stage_shim() {
    push_scripts
    cc='cc -O2 -fno-omit-frame-pointer -shared -fPIC -o mutexshim.so mutexshim.c -ldl -lpthread'
    if [ "${NATIVE:-0}" = 1 ]; then
        rsh "cd $(q "$RD/scripts") && $cc" || die "shim build failed"
    else
        rsh "docker run --rm --user \$(id -u):\$(id -g) -v $(q "$RD/scripts"):/s -w /s $(q "$LAB_IMAGE") $cc" \
            || die "shim build failed"
    fi
    printf '%s\n' "shim built: $RD/scripts/mutexshim.so"
}

# start TAG SCRIPT KEY=VALUE...: run SCRIPT detached, so an ssh drop cannot
# signal it. The output goes to results/TAG/run.log.
start() {
    tag=$1 script=$2; shift 2
    check_name tag "$tag"
    push_scripts
    out=$RD/results/$tag
    envs=""
    for kv in "$@"; do envs="$envs $(q "$kv")"; done
    rsh "rm -rf $(q "$out") && mkdir -p $(q "$out") && chmod 1777 $(q "$out")"
    if [ "${NATIVE:-0}" = 1 ]; then
        [ "${PERF_KERNEL:-0}" = 1 ] && echo "run.sh: PERF_KERNEL=1 has no effect with NATIVE=1" >&2
        # R holds the control socket: keep it short, a unix socket path has at most 107 bytes
        rsh "cd $(q "$RD") && env $envs OUT=$(q "$out") TREES=$(q "$RD/trees") R=$(q "/tmp/scaling-$tag") \
            WWW=$(q "$RD/www-$tag") OHA=$(q "$OHA") setsid nohup sh $(q "$RD/scripts/$script") \
            > $(q "$out/run.log") 2>&1 < /dev/null & echo \$! > $(q "$out/pid")"
    else
        e=""
        for kv in "$@"; do e="$e -e $(q "$kv")"; done
        # Only profile.sh needs a capability: PERFMON for perf, SYS_PTRACE for the
        # strace fallback. A capability does not grant perf privilege by itself:
        # perf checks the initial user namespace, so it counts only in a rootful
        # container (docs/perf/scaling-kit.md, "Perf privileges"). The container
        # runs as its root: with --user its CapEff is 0, and perf is refused.
        # no-new-privileges: no exec in it can gain more than these.
        caps=""
        if [ "$script" = profile.sh ]; then
            caps="--cap-add PERFMON --cap-add SYS_PTRACE --security-opt no-new-privileges"
            # PERF_KERNEL=1: kernel symbols at kptr_restrict 1, and the futex tracepoint
            [ "${PERF_KERNEL:-0}" = 1 ] && caps="$caps --cap-add SYSLOG -v /sys/kernel/tracing:/sys/kernel/tracing:ro"
        fi
        rsh "docker run -d --rm --name $(q "scaling-$tag") $caps \
            -v $(q "$RD/trees"):/t:ro -v $(q "$RD/scripts"):/lab:ro -v $(q "$out"):/out \
            -v $(q "$OHA"):/usr/local/bin/oha:ro $e -e OUT=/out $(q "$LAB_IMAGE") \
            sh -c $(q "sh /lab/$script > /out/run.log 2>&1")" >/dev/null
    fi
    printf '%s\n' "started $script as $tag; log $out/run.log"
}

# check_names VARIANTS WORKLOADS: each word is a path component in sweep.sh,
# which removes $OUT/shim/<variant>-<workload>-<n>-<run> with rm -rf.
# set -f: a "*" must reach check_name as it is, not as the file names of the cwd.
check_names() (
    set -f
    for v in $1; do check_name variant "$v"; done
    for w in $2; do check_name workload "$w"; done
)

stage_sweep() {
    check_names "${VARIANTS:-master}" "${WORKLOADS:-capp static}"
    start "${1:?usage: run.sh sweep TAG}" sweep.sh \
        "VARIANTS=${VARIANTS:-master}" "WORKLOADS=${WORKLOADS:-capp static}" "NS=${NS:-1 2 3}" \
        "RUNS=${RUNS:-5}" "DUR=${DUR:-30}" "WARM=${WARM:-3}" "CONNS=${CONNS:-128}" \
        "APP_PROCS=${APP_PROCS:-4}" "PAIRS=${PAIRS:-}"
}

stage_locks() {
    shim=/lab/mutexshim.so
    [ "${NATIVE:-0}" = 1 ] && shim=$RD/scripts/mutexshim.so
    check_names "${VARIANTS:-master}" "${WORKLOADS:-capp}"
    start "${1:?usage: run.sh locks TAG}" sweep.sh LOCKS=1 "SHIM=$shim" \
        "VARIANTS=${VARIANTS:-master}" "WORKLOADS=${WORKLOADS:-capp}" "NS=${NS:-1 2 3}" \
        "LRUNS=${LRUNS:-2}" "LDUR=${LDUR:-10}" "WARM=${WARM:-3}" "CONNS=${CONNS:-128}" \
        "APP_PROCS=${APP_PROCS:-4}"
}

stage_profile() {
    # V is one tree name: profile.sh runs $TREES/$V/build/sbin/unitd
    check_name variant "${V:-master}"
    check_names "" "${WORKLOADS:-capp static}"
    start "${1:?usage: run.sh profile TAG}" profile.sh \
        "N=${N:-}" "V=${V:-master}" "WORKLOADS=${WORKLOADS:-capp static}" "PERF_SEC=${PERF_SEC:-20}" \
        "C2C_G=${C2C_G:-0}" "LOAD_SEC=${LOAD_SEC:-}" "WARM=${WARM:-3}" "CONNS=${CONNS:-128}" \
        "APP_PROCS=${APP_PROCS:-4}" "PROFILE=${PROFILE:-record futex c2c}" "PERF_EVENT=${PERF_EVENT:-cycles}" \
        "PREFLIGHT_ONLY=${PREFLIGHT_ONLY:-0}" \
        "PERF_SCOPE=${PERF_SCOPE:-pids}"
}

stage_stop() {
    check_name tag "${1:?usage: run.sh stop TAG}"
    rsh "touch $(q "$RD/results/$1/STOP")"
    echo "STOP written; the run ends before its next cell"
}

# Poll every 60 s. FILE is summary.txt for a sweep or a profile, and
# locks-summary.txt for a locks run. Exit 0 when the run wrote DONE and FILE, 3 after touching
# STOP because a foreign claim showed up, 4 when the run is gone without FILE, 5 when the run
# wrote FAILED (the analysis failed, for example a run without load).
stage_watch() {
    tag=${1:?usage: run.sh watch TAG [FILE]}; file=${2:-summary.txt}
    check_name tag "$tag"; check_name file "$file"
    out=$RD/results/$tag
    while :; do
        st=$(rsh "BENCH_LOCK=$(q "$BENCH_LOCK") CLAIM_DIR=$(q "$CLAIM_DIR") LEGACY_CLAIM_MAX_H=$(q "${LEGACY_CLAIM_MAX_H:-72}") sh -s" <<EOF
$OTHER_CLAIMS
if [ -f $(q "$out/FAILED") ]; then printf '%s\n' "FAILED \$(cat $(q "$out/FAILED"))"; exit 0; fi
if [ -f $(q "$out/DONE") ] && [ -s $(q "$out/$file") ]; then echo DONE; exit 0; fi
if [ -f $(q "$out/pid") ]; then kill -0 "\$(cat $(q "$out/pid"))" 2>/dev/null && echo RUNNING || echo GONE
else docker ps -q --filter name=$(q "^scaling-$tag\$") | grep -q . && echo RUNNING || echo GONE; fi
printf '%s\n' "claims:\$(other_claims $(q "$(claim_file)"))"
EOF
        ) || { echo "watch: ssh failed, retrying"; sleep 60; continue; }
        case $st in
            DONE*) printf '%s\n' "done: $out/$file"; return 0 ;;
            FAILED*) printf '%s\n' "failed: ${st#FAILED }; see $out/run.log"; return 5 ;;
        esac
        foreign=$(printf '%s\n' "$st" | sed -n 's/^claims://p')
        if [ -n "$foreign" ]; then
            rsh "touch $(q "$out/STOP")"
            printf '%s\n' "foreign claim:$foreign; STOP written at $(date -u +%FT%TZ)"; return 3
        fi
        case $st in GONE*) printf '%s\n' "the run is gone without $file; see $out/run.log"; return 4 ;; esac
        sleep 60
    done
}

stage_fetch() {
    tag=${1:?usage: run.sh fetch TAG}
    check_name tag "$tag"
    mkdir -p "$LOCAL/$tag"
    rsync -a "$TARGET:$RD/results/$tag/" "$LOCAL/$tag/"
    printf '%s\n' "fetched to $LOCAL/$tag"
}

stage=$1
shift
case $stage in
    claim) stage_claim "$@" ;;
    release) stage_release ;;
    build) stage_build "$@" ;;
    shim) stage_shim ;;
    sweep) stage_sweep "$@" ;;
    locks) stage_locks "$@" ;;
    profile) stage_profile "$@" ;;
    stop) stage_stop "$@" ;;
    watch) stage_watch "$@" ;;
    fetch) stage_fetch "$@" ;;
esac
