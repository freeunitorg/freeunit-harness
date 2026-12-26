#!/bin/sh
# Tests with the stand-in API and a toy bug: no key, no money.  Needs git, cc, bwrap, socat and "npm ci".
case "${1:-}" in -h | --help) echo "Usage: sh test.sh    (ONE_BOX=1 keeps only the SDK sandbox, KEEP=1 keeps the files)"; exit 0 ;; esac
cd "$(dirname "$0")" || exit 1
T=$(mktemp -d "${TMPDIR:-/var/tmp}/fu-debugger-test.XXXXXX") || exit 1
export ANTHROPIC_BASE_URL=http://127.0.0.1:8398 ANTHROPIC_API_KEY=sk-ant-fake-secret NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
export PROBE_TOKEN=probe-token-value
export FU_DEBUGGER_STATE="$T/state" FAKE_LOG="$T/api.log"
git init -q "$T/repo"
printf 'int main(void) { return 1; }\n' > "$T/repo/a.c"
git -C "$T/repo" add a.c
git -C "$T/repo" -c user.name=t -c user.email=t@localhost -c commit.gpgsign=false commit -qm toy
printf '{"name":"toy","repo":"repo","symptom":"exit 1","build":"cc -o a a.c","check":"./a"}\n' > "$T/case.json"
printf '{"name":"healthy","repo":"repo","symptom":"none","check":"true"}\n' > "$T/healthy.json"
BOX=; [ -n "$ONE_BOX" ] && BOX=--one-box
API=
trap 'kill $API 2>/dev/null; rm -f "$HOME/.fu-debugger-probe.$$"*; [ -n "$KEEP" ] || rm -rf "$T"; echo "tmp $T"' EXIT
bad=0
ok() { if [ "$2" = "$3" ]; then echo "ok    $1"; else echo "FAIL  $1: want $2, got $3"; bad=1; fi; }
api() { [ -n "$API" ] && kill "$API" && wait "$API"; : > "$FAKE_LOG"; FAKE_BASH=$1 node fake-api.mjs & API=$!; sleep 1; }
report() { cat "$T"/state/runs/*-"$1"-*/report.json; }

api 'true'
node debug.ts $BOX "$T/healthy.json" > "$T/out" 2>&1
ok "no bug: exit 3" 3 $?
ok "no bug: the API is not asked" 0 "$(wc -l < "$FAKE_LOG")"

echo host-secret > "$T/secret"
homes="$HOME/.fu-debugger-probe.$$"; echo home-secret > "$homes"
api 'echo "key=[$ANTHROPIC_API_KEY]"; echo "other=[$PROBE_TOKEN]"; echo "keys=$(cat /proc/[0-9]*/environ 2>/dev/null | tr "\0" "\n" | grep -c sk-ant-fake)"; cat '"$T"'/secret '"$homes"'; echo x > '"$T"'/escaped; echo x > '"$homes"'.new; echo "run=$(ls -A /run 2>/dev/null | wc -l) cases=$(ls -A '"$PWD"'/cases 2>/dev/null | wc -l)"; sed -i s/return\ 1/return\ 0/ a.c; cc -o a a.c && echo compiled-$((6*7))'
node debug.ts $BOX "$T/case.json" > "$T/out" 2>&1
ok "a fix that works: exit 0" 0 $?
ok "a fix that works: verdict" 1 "$(report toy | grep -c '"verdict": "fixed"')"
ok "the shell ran" 1 "$(grep -c 'key=\[' "$FAKE_LOG" | sed 's/^[1-9][0-9]*$/1/')"
ok "the key does not reach the shell" 1 "$(grep -c 'key=\[\]' "$FAKE_LOG" | sed 's/^[1-9][0-9]*$/1/')"
ok "the shell cannot write outside its copy" 0 "$(ls "$T/escaped" 2>/dev/null | wc -l)"
ok "other variables of the caller stay out" 1 "$(grep -c 'other=\[\]' "$FAKE_LOG" | sed 's/^[1-9][0-9]*$/1/')"
ok "no process shows the key" 1 "$(grep -c 'keys=0' "$FAKE_LOG" | sed 's/^[1-9][0-9]*$/1/')"
ok "the shell reads no file of the host's home or tmp" 0 "$(grep -cE 'host-secret.n|home-secret' "$FAKE_LOG")"
ok "the shell sees no socket in /run and no case" 1 "$(grep -c 'run=0 cases=0' "$FAKE_LOG" | sed 's/^[1-9][0-9]*$/1/')"
ok "the shell cannot write into the home" 0 "$(ls "$homes.new" 2>/dev/null | wc -l)"
ok "the shell can compile in its copy" 1 "$(grep -c 'compiled-42' "$FAKE_LOG" | sed 's/^[1-9][0-9]*$/1/')"
ok "the report lists what the shell started" 1 "$(report toy | grep -c '"sed"')"
ok "one-hour cache is asked for" 1 "$(grep -c '"ttl":"1h"' "$FAKE_LOG" | sed 's/^[1-9][0-9]*$/1/')"

rm -rf "$T/state/runs"
api 'sed -i s/return\ 1/return\ 2/ a.c'
node debug.ts $BOX "$T/case.json" > "$T/out" 2>&1
ok "a wrong fix: exit 1" 1 $?
ok "a wrong fix: verdict" 1 "$(report toy | grep -c 'the check still fails')"
[ $bad = 0 ] || tail -40 "$T/out"
exit $bad
