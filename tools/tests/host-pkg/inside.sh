#!/bin/sh
# The whole life of a package, as root on a throwaway Alpine container. NEVER on a real host.
# Usage: sh inside.sh, started by run.sh. The repository's tools/ is at /t, read only.
set -eu
[ -e /.dockerenv ] || { echo 'only in a container' >&2; exit 2; }
P=/tmp/demo
cp -R /t/tests/host-pkg/demo "$P"
n=0
ok() { n=$((n + 1)); echo "ok $n $*"; }
bad() { echo "NOT OK: $*" >&2; sed 's/^/  | /' /tmp/out >&2; exit 1; }
# expect CODE TEXT COMMAND...: the exit code, and a part of the output
expect() {
    code=$1 text=$2
    shift 2
    r=0
    PKG_WAIT=2 sh /t/host-pkg/pkg.sh -p "$P" "$@" >/tmp/out 2>&1 || r=$?
    [ "$r" = "$code" ] || bad "$* gave exit $r, expected $code"
    grep -qF -- "$text" /tmp/out || bad "$* did not say: $text"
    ok "$* -> $code, $text"
}
is() { what=$1; shift; "$@" || { : >/tmp/out; bad "$what"; }; ok "$what"; }
no() { ! "$@"; }
L=/usr/local/lib/fu-demo D=/var/lib/fu-demo T=/etc/crontabs/fu-demo

expect 1 'crond is not running' doctor
expect 1 'nothing was changed' install
is 'a refused install makes no user' no id fu-demo
crond
expect 0 'Nothing is missing' doctor
is 'doctor writes nothing' no test -e /var/lib/fu-pkg
expect 1 'is not installed' check
expect 1 'is not installed' update
expect 1 'none' status
expect 1 'not installed by this installer' remove
expect 1 'not installed by this installer' purge --apply

addgroup -S fu-demo
expect 1 'a group fu-demo exists' install
is 'a strange group stays' grep -q '^fu-demo:' /etc/group
delgroup fu-demo

adduser -S -D -H fu-demo
expect 1 'did not make it' install
is 'a strange user stays' id fu-demo
deluser fu-demo

expect 0 'Installed fu-demo' install
is 'one round has run' test "$(wc -l <$D/rounds)" = 1
is 'the round ran as its user' test "$(stat -c %U $D/rounds)" = fu-demo
is 'the program is of root' test "$(stat -c %U:%a $L/round.sh)" = root:755
expect 0 'fu-demo works' check
expect 0 'rounds: 1' status
expect 1 'use update' install

echo '# changed' >>$L/round.sh
expect 1 'files: changed' check
echo 'greeting=mine' >$L/demo.conf
rm "$P/old.sh"
sed -i 's/ old.sh//' "$P/package.sh"
expect 0 'Kept your' update
is 'settings stay at an update' grep -q mine $L/demo.conf
is 'a file that left the package is gone' no test -e $L/old.sh
expect 0 'fu-demo works' check

before=$(cat $L/round.sh $T)
printf '#!/bin/sh\nexit 1\n' >"$P/round.sh"
echo new >"$P/extra"
sed -i "s/^SCHEDULE=.*/SCHEDULE='5 * * * *'\nFILES=extra/" "$P/package.sh"
expect 1 'the old files and the old schedule are back' update
is 'a failed update brings the old program and schedule back' test "$(cat $L/round.sh $T)" = "$before"
is 'and takes its new file away' no test -e $L/extra
expect 0 'fu-demo works' check
cp /t/tests/host-pkg/demo/round.sh "$P/round.sh"

rm $L/round.sh
expect 0 'Updated fu-demo' update
expect 0 'fu-demo works' check

# A new file cannot be written. It is not the last one, and its old copy is still there, so only the
# status of that one step can tell. An install in front of the real one fails for it.
before=$(cat $L/round.sh $T)
mkdir /tmp/fail
printf '#!/bin/sh\ncase "$*" in *.new.round.sh) exit 1 ;; esac\nexec %s "$@"\n' "$(command -v install)" >/tmp/fail/install
chmod 755 /tmp/fail/install
echo '# next version' >>"$P/round.sh"
echo new >"$P/after.sh"
sed -i '/^FILES=extra/d' "$P/package.sh"
sed -i "s/^SCRIPTS=.*/SCRIPTS='round.sh after.sh'/" "$P/package.sh"
path=$PATH
PATH=/tmp/fail:$PATH
expect 1 'the old files and the old schedule are back' update
PATH=$path
is 'a file that could not be written leaves the old program and schedule' test "$(cat $L/round.sh $T)" = "$before"
is 'and no file after it' no test -e $L/after.sh
cp /t/tests/host-pkg/demo/round.sh "$P/round.sh"
sed -i "s/^SCRIPTS=.*/SCRIPTS='round.sh'/" "$P/package.sh"
rm -r /tmp/fail "$P/after.sh"

# The schedule cannot be set after a good round: still a failed update. A crontab that fails once.
before=$(cat $L/round.sh $T)
mkdir /tmp/fail
printf '#!/bin/sh\nif [ "$3" = - ] && [ ! -e /tmp/fail/once ]; then : >/tmp/fail/once; exit 1; fi\nexec %s "$@"\n' "$(command -v crontab)" >/tmp/fail/crontab
chmod 755 /tmp/fail/crontab
echo '# next version' >>"$P/round.sh"
path=$PATH
PATH=/tmp/fail:$PATH
expect 1 'the old files and the old schedule are back' update
PATH=$path
is 'a schedule that could not be set leaves the old program and schedule' test "$(cat $L/round.sh $T)" = "$before"
expect 0 'fu-demo works' check
cp /t/tests/host-pkg/demo/round.sh "$P/round.sh"
rm -r /tmp/fail

# A second run that comes while the first one is still looking around is turned away. A pgrep that
# starts a remove in the middle of an update.
mkdir /tmp/fail
printf '#!/bin/sh\nif [ ! -e /tmp/fail/once ]; then : >/tmp/fail/once; sh /t/host-pkg/pkg.sh -p %s remove >/tmp/fail/second 2>&1; fi\nexec %s "$@"\n' "$P" "$(command -v pgrep)" >/tmp/fail/pgrep
chmod 755 /tmp/fail/pgrep
path=$PATH
PATH=/tmp/fail:$PATH
expect 0 'Updated fu-demo' update
PATH=$path
is 'the second run was turned away' grep -q 'another run' /tmp/fail/second
expect 0 'fu-demo works' check
rm -r /tmp/fail

# A settings file that the package does not name any more is still the owner's.
sed -i "s/^SETTINGS=.*/SETTINGS=''/" "$P/package.sh"

su -s /bin/sh fu-demo -c 'sleep 30' &
job=$!
sleep 1
expect 1 'still at work' remove
is 'nothing is deleted under a running round' test -x $L/round.sh
expect 1 'the schedule is off' remove
crontab -u fu-demo - </var/lib/fu-pkg/fu-demo/schedule
expect 1 'the schedule is back' update
is 'an update that cannot start keeps the schedule' test -e $T
kill "$job" 2>/dev/null || :
wait "$job" 2>/dev/null || :
expect 0 'Removed fu-demo' remove
is 'remove keeps the data' test -s $D/rounds
is 'remove keeps the settings, also one that left the package' grep -q mine $L/demo.conf
cp /t/tests/host-pkg/demo/package.sh "$P/package.sh"
sed -i 's/ old.sh//' "$P/package.sh"
is 'remove takes the program' no test -e $L/round.sh
is 'remove takes what prepare made' no test -e $L/made-by-prepare
is 'remove takes the schedule' no test -e $T
expect 1 'state: removed' check
expect 0 'Installed fu-demo' install
is 'the data are used again' test "$(wc -l <$D/rounds)" = 6
is 'the settings are used again' grep -q mine $L/demo.conf

expect 0 'Nothing was changed' purge
is 'a plain purge deletes nothing' test -s $D/rounds
ln -s /etc/passwd $D/link
expect 0 'Deleted fu-demo' purge --apply
is 'a link in the data is not followed' test -s /etc/passwd
for f in $L $D $T /var/lib/fu-pkg/fu-demo; do is "purge deletes $f" no test -e $f; done
is 'purge deletes the user' no id fu-demo
is 'purge deletes the group' no grep -q '^fu-demo:' /etc/group

printf '#!/bin/sh\nexit 1\n' >"$P/round.sh"
expect 1 'is not finished' install
is 'an unfinished install has no schedule' no test -e $T
cp /t/tests/host-pkg/demo/round.sh "$P/round.sh"
expect 0 'Installed fu-demo' install
expect 0 'Deleted fu-demo' purge --apply
echo "all $n passed"
