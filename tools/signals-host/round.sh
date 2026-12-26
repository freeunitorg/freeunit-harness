#!/bin/sh
# One round, started by cron: signals into bus.log, the state into state.json. An error goes into errors, with its time.
set -eu
DIR=/var/lib/fu-bus LIB=/usr/local/lib/fu-bus
. "$LIB/round.conf"
export INBOX_LOG="$DIR/bus.log" INBOX_SENDER=watcher@sh SIGNALS_GH="$LIB/gh.py" SIGNALS_TOKEN_FILE="$DIR/token"
umask 077
exec 9>"$DIR/round.lock"
flock -n 9 || exit 0
note() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" >>"$DIR/errors"; }
[ -s "$DIR/token" ] || { note 'no token'; exit 1; }
# shellcheck disable=SC2086 # OPTIONS is a list of words
if ! why=$(timeout 300 nice -n 10 "$LIB/signals" pr "$REPO" "$MILESTONE" $OPTIONS 2>&1 >/dev/null); then
    note "$(printf '%s' "$why" | tail -n 1 | cut -c 1-200)"
    exit 1
fi
"$LIB/signals" state >"$DIR/state.json.new"
mv "$DIR/state.json.new" "$DIR/state.json"
