#!/bin/sh
# perf-job.sh -- run one perf lab job on the perf box and compare A with B.
#
# USAGE
#   tools/perf-job.sh JOBFILE
#
# One argument, the job file (KEY=VALUE lines, see tools/perf-lab/jobs/).
# The box comes from run/lab.env (gitignored; copy tools/perf-lab/lab.env.example),
# or from the file named by LAB_ENV, read by tools/lib/env.sh. A value set in
# the environment wins. Nothing host-specific is in tracked files.
#
# What it does: syncs tools/perf-lab to the box, starts remote.sh detached
# (claim, idle gate, fetch, build A and B in the lab image, run the cells,
# release), polls until it ends, copies the run directory back, and runs
# tools/perf-compare.py on it.
#
# OUTPUT
#   stderr: progress.  stdout: exactly one line, ready to paste:
#     PERF <job> <run>: <verdict line> | report <dir>/compare.txt | json <dir>/summary.json
#   exit 0 done (read the verdict), 75 box busy or outside the window (nothing
#   measured), 1 error, 2 bad job file, 78 lab.env missing or wrong.
#   PERF_JOB_CHECK=1 tools/perf-job.sh JOBFILE  parses and validates only.
#
# Docs: docs/perf/perf-lab.md
set -u
case ${1:-} in
    -h|--help) sed -n '2,/^set -u$/p' "$0" | sed 's/^# \{0,1\}//; $d'; exit 0 ;;
esac
HARNESS=$(cd "$(dirname "$0")/.." && pwd)
say() { printf 'perf-job: %s\n' "$*" >&2; }
usage_die() { say "$*"; exit 2; }
lab_die() { say "$*"; exit 78; }   # a fault of this machine, not of the job

[ $# -eq 1 ] || usage_die "usage: tools/perf-job.sh JOBFILE   (or a run directory, to resume)"
JOBFILE=$1
RESUME=0
if [ -d "$JOBFILE" ] && [ -f "$JOBFILE/job.env" ]; then RESUME=1
elif [ ! -f "$JOBFILE" ]; then usage_die "no job file $JOBFILE"; fi

# ---- lab.env --------------------------------------------------------------
# shellcheck disable=SC2034  # read by tools/lib/env.sh
LAB_HARNESS=$HARNESS
# shellcheck source=lib/env.sh
. "$HARNESS/tools/lib/env.sh"
[ -f "$LAB_ENV" ] || lab_die "no $LAB_ENV. Copy tools/perf-lab/lab.env.example to run/lab.env and fill it in."
# Strict here, unlike the other tools: a misspelt key such as SERVR_CPUS would
# leave a default in place and measure on the wrong cores, and nothing in the
# result would show it. Every key the template documents is accepted.
lab_env_load --strict --export \
    || lab_die "$LAB_ENV has errors (see above); the keys are in tools/perf-lab/lab.env.example"
# ASCII classes spelt out: a range such as [A-Z] follows the locale in some shells.
UPPER=ABCDEFGHIJKLMNOPQRSTUVWXYZ
ALNUM=${UPPER}abcdefghijklmnopqrstuvwxyz0123456789
read_kv() {  # file allowed-keys (KEY|KEY|...) -> exports KEY=VALUE pairs; refuses anything else
    rk_file=$1 rk_allow=$2 rk_n=0
    while IFS= read -r rk_line || [ -n "$rk_line" ]; do
        rk_n=$((rk_n + 1))
        rk_line=${rk_line%%#*}; rk_line=${rk_line%"${rk_line##*[![:space:]]}"}
        [ -z "$rk_line" ] && continue
        rk_k=${rk_line%%=*}
        case "$rk_line" in *=*) ;; *) rk_k="" ;; esac
        case "$rk_k" in
        ""|[!${UPPER}_]*|*[!${UPPER}0123456789_]*) usage_die "$rk_file:$rk_n: not KEY=VALUE: $rk_line" ;;
        esac
        case "|$rk_allow|" in *"|$rk_k|"*) ;; *) usage_die "$rk_file:$rk_n: unknown key $rk_k" ;; esac
        rk_v=${rk_line#*=}
        rk_v=${rk_v#\"}; rk_v=${rk_v%\"}; rk_v=${rk_v#\'}; rk_v=${rk_v%\'}
        eval "$rk_k=\$rk_v"; export "${rk_k?}"   # rk_k is a checked name
    done < "$rk_file"
}
getv() {  # name -> the value of that variable, empty when unset
    eval "printf '%s' \"\${$1:-}\""
}
shq() {  # value -> one shell word that "." reads back as that value
    case "$1" in
    "") printf "''" ;;
    *[!${ALNUM}_./:@%+=-]*)
        sq_r="" sq_s=$1
        while :; do
            case "$sq_s" in
            *\'*) sq_r="$sq_r${sq_s%%\'*}'\\''"; sq_s=${sq_s#*\'} ;;
            *) break ;;
            esac
        done
        printf "'%s'" "$sq_r$sq_s" ;;
    *) printf '%s' "$1" ;;
    esac
}
missing=""
for k in PERF_HOST REMOTE_WORKDIR CLAIM_DIR LAB_IMAGE OHA REPO_URL SERVER_CPUS LOAD_CPUS PERF_WINDOW GOVERNOR; do
    [ -n "$(getv "$k")" ] || missing="$missing $k"
done
[ -z "$missing" ] || lab_die "$LAB_ENV is missing:$missing (see tools/perf-lab/lab.env.example)"
case "$GOVERNOR" in record|require-performance) ;; *) lab_die "GOVERNOR must be record or require-performance" ;; esac

SSH_TARGET="${SSH_USER:+$SSH_USER@}$PERF_HOST"
W=$REMOTE_WORKDIR

if [ "$RESUME" = 1 ]; then
    LOCAL=$(cd "$JOBFILE" && pwd)
    # shellcheck disable=SC1091
    . "$LOCAL/job.env"
    RDIR=$W/runs/$RUN_ID
    : "${PRIMARY:=server_us}" "${NULL_LIMIT_PCT:=5}"
    say "resuming run $RUN_ID"
else
# ---- job file -------------------------------------------------------------
JOB_KEYS='JOB|REV_A|REV_B|PATCH_A|PATCH_B|WORKLOAD|CONNS|DUR|WARM|REPS|RATE|APP_PROCS|PERF|STRACE|STRACE_SEC|STRACE_RATE|NULL_GATE|NULL_LIMIT_PCT|PRIMARY|FUNCS|CONFIGURE_ARGS|CONFIGURE_ARGS_A|CONFIGURE_ARGS_B|ISSUE|EXPECT|FALSIFY|AE|HEADERS_FILE'
# shellcheck disable=SC2034  # written to job.env through getv below
WORKLOAD=hello CONNS=6 DUR=8 WARM=2 REPS=2 RATE="" APP_PROCS=4 PERF=0 STRACE=0
# shellcheck disable=SC2034  # as above
STRACE_SEC=3 STRACE_RATE=2000 NULL_GATE=1 NULL_LIMIT_PCT=5 PRIMARY=server_us FUNCS=""
CONFIGURE_ARGS="" CONFIGURE_ARGS_A="" CONFIGURE_ARGS_B="" PATCH_A="" PATCH_B="" JOB="" REV_A="" REV_B="" AE="" HEADERS_FILE=""
read_kv "$JOBFILE" "$JOB_KEYS"
[ -n "$JOB" ] && [ -n "$REV_A" ] && [ -n "$REV_B" ] || usage_die "$JOBFILE needs JOB, REV_A and REV_B"
case "$JOB" in *[!${ALNUM}._-]*) usage_die "JOB may hold only letters, digits, dot, dash, underscore" ;; esac
case "$WORKLOAD" in
hello|server|static1k|static1k-hdrs|capp) ;;
py-wsgi-len|py-wsgi-stream|py-wsgi-threads|py-asgi-len|py-asgi-stream|py-fastapi)
    # Python apps in tools/perf-lab/www/py; the image needs python3-dev and /opt/pyvenv
    # (tools/perf-lab/Dockerfile.base). py-wsgi-threads runs 4 threads per process.
    [ -d "$HARNESS/tools/perf-lab/www/py" ] || usage_die "WORKLOAD $WORKLOAD: tools/perf-lab/www/py is missing" ;;
rx0|rx1|rx32|drupal-ci)
    # Router-only workloads: the config is a file that cells.sh PUTs.
    conf=$HARNESS/tools/perf-lab/conf/$WORKLOAD.json
    python3 -c 'import json, sys; json.load(open(sys.argv[1]))' "$conf" 2>/dev/null \
        || usage_die "WORKLOAD $WORKLOAD: $conf is missing or not valid JSON" ;;
*) usage_die "WORKLOAD $WORKLOAD is not built yet (hello, server, static1k, static1k-hdrs, capp, rx0, rx1, rx32, drupal-ci, py-wsgi-len, py-wsgi-stream, py-wsgi-threads, py-asgi-len, py-asgi-stream, py-fastapi)" ;;
esac
for v in CONFIGURE_ARGS CONFIGURE_ARGS_A CONFIGURE_ARGS_B; do
    case "$(getv "$v")" in
    *[!${ALNUM}\ ,.=/_+-]*) usage_die "$v may hold only letters, digits, blanks and , . = / _ + -" ;;
    esac
done
case "$AE" in
*[!${ALNUM}\ ,.\;=*-]*) usage_die "AE may hold only token characters, blanks, commas, dots, semicolons, = and *" ;;
esac
if [ -n "$HEADERS_FILE" ]; then
    case "$HEADERS_FILE" in
    /*) usage_die "HEADERS_FILE must be relative to the harness root: $HEADERS_FILE" ;;
    esac
    hf_src=$HARNESS/$HEADERS_FILE
    [ -f "$hf_src" ] || usage_die "HEADERS_FILE $HEADERS_FILE not found"
    hf_n=$(awk 'NF == 0 || /^#/ { next } { n++ } END { print n + 0 }' "$hf_src")
    [ "$hf_n" -le 64 ] || usage_die "HEADERS_FILE $HEADERS_FILE has $hf_n header lines (limit 64)"
    hf_bad=$(awk 'NF == 0 || /^#/ { next } index($0, ":") == 0 { print NR; exit }' "$hf_src")
    [ -z "$hf_bad" ] || usage_die "HEADERS_FILE $HEADERS_FILE:$hf_bad: not Name: value"
fi
case "$REPS" in ""|*[!0123456789]*) REPS_OK=0 ;; *) REPS_OK=1 ;; esac
[ "$REPS_OK" = 1 ] && [ "$REPS" -ge 2 ] && [ $((REPS % 2)) = 0 ] \
    || usage_die "REPS must be even and at least 2: each normal block needs its swapped twin"
JOBDIR=$(cd "$(dirname "$JOBFILE")" && pwd)
for p in PATCH_A PATCH_B; do
    v=$(getv "$p"); [ -z "$v" ] && continue
    case "$v" in /*) ;; *) v=$JOBDIR/$v ;; esac
    [ -f "$v" ] || usage_die "$p file $v not found"
    eval "$p=\$v"   # p is PATCH_A or PATCH_B
done

ncells=$(printf '%s\n' "$CONNS" | wc -w)
# One phase (null only) when A and B would be the same build.
nph=2
[ "$REV_A" = "$REV_B" ] && [ -z "$PATCH_A$PATCH_B" ] && [ "$CONFIGURE_ARGS_A" = "$CONFIGURE_ARGS_B" ] && nph=1
per_block=$(( 8 * (WARM + DUR + 2) + (STRACE == 1 ? 2 * (WARM + STRACE_SEC + 3) : 0) ))
EST_MIN=$(( (REPS * ncells * nph * per_block + 59) / 60 ))
RUN_ID="$JOB-$(date -u +%Y%m%dT%H%M%SZ)"
LAB_WHO="${LAB_WHO:-${USER:-agent}@$(hostname -s)}"
RDIR=$W/runs/$RUN_ID
LOCAL=${LAB_RESULTS:-$HARNESS/run/perf-lab}/$RUN_ID
say "job $JOB, run $RUN_ID, about $EST_MIN min of cells on $PERF_HOST"
say "if this command is interrupted, resume with: tools/perf-job.sh $LOCAL"
if [ "${PERF_JOB_CHECK:-0}" = 1 ]; then
    printf '%s\n' "CHECK $JOB: ok, phases $nph, cells '$CONNS', $REPS blocks, about $EST_MIN min of cells, \
configure A '$(set -- $CONFIGURE_ARGS $CONFIGURE_ARGS_A; printf '%s' "$*")' B '$(set -- $CONFIGURE_ARGS $CONFIGURE_ARGS_B; printf '%s' "$*")'"; exit 0
fi

mkdir -p "$LOCAL" || usage_die "cannot create $LOCAL"
if [ -n "$HEADERS_FILE" ]; then
    HEADERS_NAME=$(basename "$HEADERS_FILE")
    cp "$HARNESS/$HEADERS_FILE" "$LOCAL/$HEADERS_NAME" || usage_die "cannot copy HEADERS_FILE $HEADERS_FILE"
    HEADERS_FILE=$HEADERS_NAME
fi

# ---- resolved env for the box ---------------------------------------------
: "${BUILD_JOBS:=8}" "${SHORT_JOB_MIN:=15}" "${IDLE_MAX_PCT:=5}" "${WAIT_MAX_MIN:=30}" "${LEGACY_CLAIM_MAX_H:=72}"
{
    for k in JOB RUN_ID LAB_WHO EST_MIN REV_A REV_B WORKLOAD CONNS DUR WARM REPS RATE APP_PROCS \
             PERF STRACE STRACE_SEC STRACE_RATE NULL_GATE NULL_LIMIT_PCT PRIMARY FUNCS CONFIGURE_ARGS CONFIGURE_ARGS_A CONFIGURE_ARGS_B AE HEADERS_FILE \
             REMOTE_WORKDIR CLAIM_DIR LAB_IMAGE OHA REPO_URL SERVER_CPUS LOAD_CPUS PERF_WINDOW \
             GOVERNOR SHORT_JOB_MIN IDLE_MAX_PCT WAIT_MAX_MIN LEGACY_CLAIM_MAX_H BUILD_JOBS; do
        printf '%s=%s\n' "$k" "$(shq "$(getv "$k")")"
    done
    printf 'PATCH_A=%s\nPATCH_B=%s\n' "$(shq "${PATCH_A:+patch-A.diff}")" "$(shq "${PATCH_B:+patch-B.diff}")"
} > "$LOCAL/job.env"
cp "$JOBFILE" "$LOCAL/job.txt"
[ -n "$PATCH_A" ] && cp "$PATCH_A" "$LOCAL/patch-A.diff"
[ -n "$PATCH_B" ] && cp "$PATCH_B" "$LOCAL/patch-B.diff"

# Each run gets its own copy of the lab scripts: a later job's sync must
# never rewrite a script that a running job is still reading.
ssh -o BatchMode=yes -o ConnectTimeout=15 "$SSH_TARGET" "mkdir -p '$RDIR/lab'" \
    || { say "cannot reach $SSH_TARGET"; exit 1; }
rsync -a "$LOCAL/" "$SSH_TARGET:$RDIR/" \
    && rsync -a --exclude testdata --exclude jobs "$HARNESS/tools/perf-lab/" "$SSH_TARGET:$RDIR/lab/" || { say "rsync to the box failed"; exit 1; }
ssh -o BatchMode=yes "$SSH_TARGET" \
    "cd '$RDIR' && setsid nohup sh '$RDIR/lab/remote.sh' '$RDIR' > remote.log 2>&1 < /dev/null &" \
    || { say "cannot start remote.sh"; exit 1; }
fi

# ---- poll ------------------------------------------------------------------
deadline=$(( $(date +%s) + (EST_MIN + ${WAIT_MAX_MIN:-30} + 30) * 60 ))
last=""
while :; do
    sleep 20
    st=$(ssh -o BatchMode=yes -o ConnectTimeout=15 "$SSH_TARGET" \
        "cat '$RDIR/exit' 2>/dev/null; echo; tail -n 1 '$RDIR/remote.log' 2>/dev/null" 2>/dev/null) || continue
    code=$(printf '%s\n' "$st" | head -1); msg=$(printf '%s\n' "$st" | tail -n 1)
    [ "$msg" != "$last" ] && say "$msg" && last=$msg
    [ -n "$code" ] && break
    [ "$(date +%s)" -gt "$deadline" ] && { say "no result by the deadline; the run may still be going: $SSH_TARGET:$RDIR"; exit 1; }
done
rsync -a "$SSH_TARGET:$RDIR/" "$LOCAL/" || say "warning: copying the run back failed"

case "$code" in
75) printf '%s\n' "PERF $JOB $RUN_ID: BUSY, nothing measured: $(cat "$LOCAL/busy" 2>/dev/null) | log $LOCAL/remote.log"; exit 75 ;;
0) ;;
*) printf '%s\n' "PERF $JOB $RUN_ID: ERROR: $(cat "$LOCAL/error" 2>/dev/null) | log $LOCAL/remote.log"; exit 1 ;;
esac

python3 "$HARNESS/tools/perf-compare.py" "$LOCAL/results.tsv" --meta "$LOCAL/meta.txt" \
    --json "$LOCAL/summary.json" --primary "$PRIMARY" --null-limit "$NULL_LIMIT_PCT" > "$LOCAL/compare.txt" \
    || { printf '%s\n' "PERF $JOB $RUN_ID: ERROR: perf-compare failed | $LOCAL"; exit 1; }
cat "$LOCAL/compare.txt" >&2
printf '%s\n' "PERF $JOB $RUN_ID: $(head -1 "$LOCAL/compare.txt") | report $LOCAL/compare.txt | json $LOCAL/summary.json"
