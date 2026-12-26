# shellcheck shell=sh disable=SC2034
# The package of the test: counts its rounds.
NAME=fu-demo
ABOUT='counts its rounds'
SCRIPTS='round.sh old.sh'
SETTINGS='demo.conf'
SCHEDULE='3-59/10 * * * *'
ROUND='@LIB@/round.sh @DIR@'
CHECK='test -s @DIR@/rounds'
pkg_prepare() { : >"$LIB/made-by-prepare"; }
pkg_status() { say "rounds: $(wc -l <"$DIR/rounds")"; }
