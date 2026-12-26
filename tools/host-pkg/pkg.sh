#!/bin/sh
# One installer for small programs that run by the clock on an Alpine host.
#
# Usage: sh pkg.sh [-p FOLDER] COMMAND
#   doctor         what is missing on this host; changes nothing
#   install        put the files, make the user, run the first round, set the schedule
#   check          does it work: the files, the schedule, the package's own check
#   status         what is installed and since when, the schedule, the size of the data
#   update         put the new files; when the check fails, the old ones come back
#   remove         take the program and the schedule away; data, settings and the user stay
#   purge          show what would be deleted for good; with --apply delete it, data too
#   -p FOLDER      the folder with package.sh (default: the folder of this script)
#
# The package is described in package.sh, see README.md next to this script.
# Everything but doctor and the plain purge needs root.
# Exit: 0 done or healthy, 1 a problem, 2 wrong usage or a wrong package.sh.
set -euf
umask 022    # what root writes here is never writable by others, whatever the caller has

usage() { sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p;}' "$0"; }
say() { printf '%s\n' "$*"; }
die() { printf 'pkg: %s\n' "$*" >&2; exit 1; }
wrong() { printf 'pkg: %s\n' "$*" >&2; exit 2; }

for a in "$@"; do case "$a" in -h|--help) usage; exit 0 ;; esac; done

self=$0
from=$(dirname "$0")
if [ "${1:-}" = -p ]; then
    [ $# -ge 2 ] || wrong '-p needs a folder'
    from=$2
    shift 2
fi
command=${1:-}
apply=no
case "$command" in
doctor|install|check|status|update|remove) [ $# -eq 1 ] || wrong "$command takes no arguments" ;;
purge)
    case "$#:${2:-}" in
    1:) ;;
    2:--apply) apply=yes ;;
    *) wrong 'purge takes only --apply' ;;
    esac ;;
'') usage >&2; exit 2 ;;
*) wrong "unknown command: $command (see --help)" ;;
esac

# ---- the package ----

[ -f "$from/package.sh" ] || wrong "no package.sh in $from"
from=$(cd -- "$from" && pwd)
NAME='' ABOUT='' FILES='' SCRIPTS='' SETTINGS='' NEEDS='' SCHEDULE='' ROUND='' CHECK='' FIRST_ROUND=yes DATA_MODE=700 MEMORY_MB=0
pkg_prepare() { :; }
pkg_status() { :; }
# shellcheck source=/dev/null
. "$from/package.sh"

case "$NAME" in
''|*[!a-z0-9-]*|[!a-z]*|*-) wrong "package.sh: NAME must be small letters, digits and -: '$NAME'" ;;
esac
[ ${#NAME} -le 30 ] || wrong 'package.sh: NAME is longer than 30 characters'
for f in $FILES $SCRIPTS $SETTINGS; do
    case "$f" in */*|*\\*|.*|-*) wrong "package.sh: a plain file name is needed, not $f" ;; esac
    [ -f "$from/$f" ] || wrong "package.sh names $f, and there is no such file"
done
[ -n "$FILES$SCRIPTS" ] || wrong 'package.sh names no files'
[ -n "$ROUND" ] || wrong 'package.sh has no ROUND'
[ "$(printf '%s\n' "$ROUND" | wc -l)" = 1 ] || wrong 'package.sh: ROUND must be one line'
[ "$(printf '%s\n' "$SCHEDULE" | awk '{print NF}')" = 5 ] || wrong 'package.sh: SCHEDULE needs five fields'
case "$ROUND" in *%*) wrong 'package.sh: cron gives % a meaning of its own, ROUND must not have it' ;; esac
case "$DATA_MODE" in 700|750|755) ;; *) wrong 'package.sh: DATA_MODE is 700, 750 or 755' ;; esac
case "$MEMORY_MB" in ''|*[!0-9]*) wrong 'package.sh: MEMORY_MB is a number' ;; esac

LIB=/usr/local/lib/$NAME DIR=/var/lib/$NAME TAB=/etc/crontabs/$NAME
BOOK=/var/lib/fu-pkg/$NAME      # of root: state, package.sums and the previous files
fill() { printf '%s\n' "$1" | sed "s|@LIB@|$LIB|g;s|@DIR@|$DIR|g"; }
ROUND=$(fill "$ROUND")
CHECK=$(fill "$CHECK")

# ---- small parts ----

state() { if [ -f "$BOOK/state" ]; then cat "$BOOK/state"; else say none; fi; }
set_state() { say "$1" >"$BOOK/state.new" && mv "$BOOK/state.new" "$BOOK/state"; }
as_user() { su -s /bin/sh "$NAME" -c "cd / && $1" </dev/null 9>&-; }
need_root() { [ "$(id -u)" = 0 ] || die "$command needs root"; }
lock() {        # only root can open the lock file, so nobody else can hold it
    umask 077
    exec 9>"/run/fu-pkg-$NAME.lock"
    umask 022
    flock -n 9 || die "another run for $NAME is at work"
}
schedule_on() { say "$SCHEDULE $ROUND >/dev/null 2>&1" >"$BOOK/schedule" && crontab -u "$NAME" - <"$BOOK/schedule"; }
schedule_off() { [ ! -e "$TAB" ] || crontab -u "$NAME" -r; }

running() {     # process ids of the user of the package
    uid=$(id -u "$NAME" 2>/dev/null) || return 0
    set +f
    for d in /proc/[0-9]*; do
        [ "$(stat -c %u "$d" 2>/dev/null)" != "$uid" ] || printf '%s ' "${d#/proc/}"
    done
    set -f
}

quiet() {       # the schedule is off: let the last round end
    i=0
    while [ -n "$(running)" ]; do
        [ "$i" -lt "${PKG_WAIT:-60}" ] || return 1
        sleep 1
        i=$((i + 1))
    done
}
busy() { die "still at work after ${PKG_WAIT:-60} s: $(running). No file was touched, $1. Run $command again later."; }

problems() {
    for c in addgroup adduser awk cmp crontab delgroup deluser flock install pgrep sed sha256sum stat su $NEEDS; do
        command -v "$c" >/dev/null || say "missing command: $c"
    done
    pgrep crond >/dev/null || say 'crond is not running'
    if [ "$MEMORY_MB" -gt 0 ]; then
        have=$(awk '/^MemAvailable/ {print int($2 / 1024)}' /proc/meminfo)
        [ "$have" -ge "$MEMORY_MB" ] || say "available memory: $have MB, needed: $MEMORY_MB MB"
    fi
    if [ "$(state)" = none ]; then
        ! id "$NAME" >/dev/null 2>&1 || say "a user $NAME exists, and this installer did not make it"
        ! grep -q "^$NAME:" /etc/group || say "a group $NAME exists, and this installer did not make it"
        for p in "$LIB" "$DIR" "$TAB"; do
            [ ! -e "$p" ] || say "$p exists, and this installer did not make it"
        done
    fi
}

no_problems() {
    found=$(problems)
    [ -z "$found" ] || { printf '%s\n' "$found" >&2; die 'nothing was changed'; }
}

put() {         # put MODE FILE...: whole files only, a round never sees half of one
    mode=$1
    shift
    for f in "$@"; do
        install -m "$mode" "$from/$f" "$LIB/.new.$f" || return 1
        mv "$LIB/.new.$f" "$LIB/$f" || return 1
    done
}

put_files() {   # called in "if" and before "||", where set -e does not work: each step returns its failure
    install -d -m 755 "$LIB" || return 1
    # Settings of each version that was here, so that remove keeps them.
    for f in $SETTINGS; do
        grep -qxF "$f" "$BOOK/settings" 2>/dev/null || say "$f" >>"$BOOK/settings" || return 1
    done
    # shellcheck disable=SC2086
    put 644 $FILES || return 1
    # shellcheck disable=SC2086
    put 755 $SCRIPTS || return 1
    for f in $SETTINGS; do
        if [ ! -e "$LIB/$f" ]; then
            put 644 "$f" || return 1
        elif ! cmp -s "$from/$f" "$LIB/$f"; then
            say "Kept your $LIB/$f, the package has another one."
        fi
    done
    # What the version before had and this one does not have.
    [ ! -f "$BOOK/package.sums" ] || awk '{print $2}' "$BOOK/package.sums" | while read -r f; do
        case " $FILES $SCRIPTS $SETTINGS " in *" $f "*) ;; *) rm -f "${LIB:?}/$f" ;; esac
    done
    # shellcheck disable=SC2086
    (cd "$LIB" && sha256sum $FILES $SCRIPTS) >"$BOOK/package.sums.new" || return 1
    mv "$BOOK/package.sums.new" "$BOOK/package.sums"
}

save_previous() {   # the whole program folder as it is, also with files missing or changed
    rm -rf "$BOOK/previous" && install -d -m 700 "$BOOK/previous" || return 1
    [ ! -d "$LIB" ] || cp -a "$LIB" "$BOOK/previous/lib" || return 1
    [ ! -f "$BOOK/settings" ] || cp -p "$BOOK/settings" "$BOOK/previous/settings" || return 1
    cp -p "$BOOK/package.sums" "$BOOK/previous/package.sums" && cp -p "$BOOK/schedule" "$BOOK/previous/schedule"
}

roll_back() {
    rm -rf "${LIB:?}"
    [ ! -d "$BOOK/previous/lib" ] || cp -a "$BOOK/previous/lib" "$LIB"
    rm -f "$BOOK/settings"
    [ ! -f "$BOOK/previous/settings" ] || cp -p "$BOOK/previous/settings" "$BOOK/settings"
    cp -p "$BOOK/previous/package.sums" "$BOOK/package.sums"
    cp -p "$BOOK/previous/schedule" "$BOOK/schedule"
    crontab -u "$NAME" - <"$BOOK/schedule"
}

start() {       # everything after the files; a function called in "if" gets no help from set -e
    pkg_prepare || { say 'pkg_prepare failed' >&2; return 1; }
    [ "$FIRST_ROUND" = no ] || as_user "$ROUND" || { say 'the first round failed' >&2; return 1; }
    [ -z "$CHECK" ] || as_user "$CHECK" || { say 'the check of the package failed' >&2; return 1; }
}

take_files() {
    kept=" $SETTINGS "
    [ ! -f "$BOOK/settings" ] || kept="$kept$(tr '\n' ' ' <"$BOOK/settings")"
    set +f
    for f in "$LIB"/* "$LIB"/.[!.]*; do
        case "$kept" in *" ${f##*/} "*) ;; *) rm -rf "$f" ;; esac
    done
    set -f
    [ ! -d "$LIB" ] || rmdir "$LIB" 2>/dev/null || :
}

# ---- commands ----

case "$command" in
doctor)
    found=$(problems)
    [ -z "$found" ] || { printf '%s\n' "$found"; exit 1; }
    say "Nothing is missing for $NAME. State: $(state)."
    ;;

install)
    need_root
    lock        # first: what another run may change is read only with the lock held
    case "$(state)" in installed|updating) die "$NAME is installed already, use update" ;; esac
    no_problems
    install -d -m 755 /var/lib/fu-pkg "$BOOK"
    set_state installing
    grep -q "^$NAME:" /etc/group || addgroup -S "$NAME"
    id "$NAME" >/dev/null 2>&1 || adduser -S -D -H -h "$DIR" -s /sbin/nologin -G "$NAME" "$NAME"
    install -d -m "$DATA_MODE" -o "$NAME" -g "$NAME" "$DIR"
    put_files || die "the files of $NAME could not be written, there is no schedule. Repair it and run install again, or run remove."
    start || die "$NAME is not finished and has no schedule. Repair it and run install again, or run remove."
    schedule_on
    set_state installed
    say "Installed $NAME. Next: sh $self -p $from check"
    ;;

update)
    need_root
    lock
    case "$(state)" in installed|updating) ;; *) die "$NAME is not installed" ;; esac
    no_problems
    schedule_off
    if ! quiet; then
        # After a broken update there is no good schedule to bring back.
        [ "$(state)" != installed ] || { crontab -u "$NAME" - <"$BOOK/schedule"; busy 'the schedule is back'; }
        busy 'the schedule is off'
    fi
    if [ "$(state)" = installed ]; then     # after a broken update the copy is still the good one
        save_previous || { crontab -u "$NAME" - <"$BOOK/schedule"; die 'the old files could not be saved, nothing was changed'; }
        set_state updating
    fi
    if put_files && start && schedule_on && set_state installed; then
        say "Updated $NAME."
    else
        roll_back
        set_state installed
        die "the new $NAME does not work, the old files and the old schedule are back"
    fi
    ;;

check)
    need_root
    [ "$(state)" = installed ] || die "$NAME is not installed (state: $(state))"
    bad=0
    (cd "$LIB" && sha256sum -c "$BOOK/package.sums" >/dev/null 2>&1) || { say 'files: changed or missing'; bad=1; }
    pgrep crond >/dev/null || { say 'crond is not running'; bad=1; }
    cmp -s "$TAB" "$BOOK/schedule" || { say 'schedule: changed or missing'; bad=1; }
    [ -z "$CHECK" ] || as_user "$CHECK" || { say 'the check of the package failed'; bad=1; }
    [ "$bad" = 0 ] || exit 1
    say "$NAME works."
    ;;

status)
    need_root
    say "$NAME: $(state)${ABOUT:+. $ABOUT}"
    [ "$(state)" != none ] || exit 1
    say "since: $(stat -c %y "$BOOK/state" | cut -c 1-19)"
    if [ -e "$TAB" ]; then say "schedule: $(cat "$TAB")"; else say 'schedule: none'; fi
    [ ! -d "$DIR" ] || say "data: $(du -sk "$DIR" | cut -f 1) KB in $DIR"
    [ "$(state)" != installed ] || pkg_status
    ;;

remove)
    need_root
    lock
    [ "$(state)" != none ] || die "$NAME is not installed by this installer"
    schedule_off
    quiet || busy 'the schedule is off'
    take_files
    rm -rf "$BOOK/previous" "$BOOK/package.sums" "$BOOK/schedule"
    set_state removed
    say "Removed $NAME. Left: the data in $DIR, the user $NAME, your settings. To delete them too: purge --apply"
    ;;

purge)
    if [ "$apply" = no ]; then
        say "Would delete for good: $LIB, $DIR with all data, the schedule, the user $NAME, $BOOK."
        [ ! -d "$DIR" ] || say "Data: $(du -sk "$DIR" 2>/dev/null | cut -f 1) KB."
        say 'Nothing was changed. To do it: purge --apply'
        exit 0
    fi
    need_root
    lock
    [ "$(state)" != none ] || die "$NAME is not installed by this installer"
    schedule_off
    quiet || busy 'the schedule is off'
    rm -rf "$LIB" "$DIR"
    ! id "$NAME" >/dev/null 2>&1 || deluser "$NAME"
    ! grep -q "^$NAME:" /etc/group || delgroup "$NAME"
    rm -rf "$BOOK"
    say "Deleted $NAME with its data."
    ;;
esac
