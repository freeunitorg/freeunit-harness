#!/bin/sh
# Install or remove the round of tools/signals on an Alpine host. Run as root in the directory of this file.
# Copy tools/signals, tools/signals.json and tools/inbox next to it first.
#   sh install.sh install | token | remove | status
# Adds: user fu-bus, /usr/local/lib/fu-bus, /var/lib/fu-bus, one crontab (every 10 minutes).
# Opens no port, changes no other service, writes nothing on GitHub, calls no model.
set -eu
U=fu-bus LIB=/usr/local/lib/fu-bus DIR=/var/lib/fu-bus TAB=/etc/crontabs/fu-bus

# $DIR belongs to the user, who could put a link there: root itself never reads or writes in it.
as_user() { su -s /bin/sh "$U" -c "umask 077; cd $DIR && $1"; }

case "${1:-}" in
install)
    for c in python3 crontab su timeout flock; do
        command -v "$c" >/dev/null || { echo "missing: $c" >&2; exit 1; }
    done
    pgrep crond >/dev/null || { echo 'crond is not running' >&2; exit 1; }
    if ! id "$U" >/dev/null 2>&1; then
        if [ -e "$DIR" ] || [ -e "$LIB" ] || [ -e "$TAB" ]; then
            echo "leftovers of $U exist, look at them first" >&2; exit 1
        fi
        addgroup -S "$U"
        adduser -S -D -H -h "$DIR" -s /sbin/nologin -G "$U" "$U"
    fi
    install -d -m 755 "$LIB"
    install -m 755 signals inbox gh.py round.sh "$LIB/"
    install -m 644 signals.json "$LIB/"
    [ -e "$LIB/round.conf" ] || install -m 644 round.conf "$LIB/"
    install -d -m 700 -o "$U" -g "$U" "$DIR"
    printf '6-59/10 * * * * %s\n' "$LIB/round.sh" | crontab -u "$U" -
    echo "Installed. Without a token a round only says so in $DIR/errors. Next: sh install.sh token"
    ;;
token)
    # Typed by the owner: it is not shown and not in the history of the shell.
    trap 'stty echo 2>/dev/null || :' EXIT
    printf 'Read-only GitHub token: ' >&2
    stty -echo 2>/dev/null || :
    read -r token
    printf '\n' >&2
    [ -n "$token" ] || { echo 'nothing entered' >&2; exit 1; }
    printf '%s\n' "$token" | as_user 'rm -f token.new; cat >token.new'
    # The new token is tried first: a wrong one leaves the old one in place.
    if ! as_user "SIGNALS_TOKEN_FILE=token.new $LIB/gh.py expires"; then
        as_user 'rm -f token.new'
        echo 'GitHub refused this token or did not answer. Nothing was changed.' >&2; exit 1
    fi
    as_user "mv token.new token && $LIB/round.sh" && echo 'The first round is done.'
    ;;
remove)
    # The log stays in $DIR until somebody deletes it on purpose; the token goes.
    crontab -u "$U" -r 2>/dev/null || :
    as_user 'rm -f token token.new'
    rm -f "$LIB/signals" "$LIB/inbox" "$LIB/gh.py" "$LIB/round.sh" "$LIB/round.conf" "$LIB/signals.json"
    [ ! -d "$LIB" ] || rmdir "$LIB"
    echo "Removed. Left on purpose: $DIR with the log, and the user $U."
    ;;
status)
    crontab -u "$U" -l
    as_user "ls -l; [ ! -s token ] || SIGNALS_TOKEN_FILE=token $LIB/gh.py expires
        for f in bus.log errors; do [ ! -s \$f ] || tail -n 5 \$f; done" || :
    ;;
*)
    sed -n '2,6p' "$0" >&2; exit 2 ;;
esac
