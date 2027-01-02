#!/bin/sh
# Tests of fu-bench with a stand-in for the API and for release-bench.py.  No key, no money, no bench host.
cd "$(dirname "$0")" || exit 1
tmp=$(mktemp -d) || exit 1
port=${FAKE_PORT:-8397}
failed=0
FAKE_LOG=$tmp/api.log FAKE_PORT=$port \
    FAKE_TEXT='words ```json
{"cases":["py-ka","; rm x","tls-ka"]}
``` words' node fake-api.mjs &
api=$!
trap 'kill "$api"; rm -r "${tmp:?}"' EXIT
sleep 1

# The stand-in for release-bench.py: it says $SAY, exits $CODE and notes its arguments.
cat > "$tmp/bench.py" <<'EOF'
import os, sys
kind = "SOAK" if "--soak" in sys.argv else "BENCH"
with open(os.environ["CALLS"], "a") as f:
    f.write("%s key=%s %s\n" % (kind, "ANTHROPIC_API_KEY" in os.environ, " ".join(sys.argv[1:])))
if os.environ["SAY"]:
    print("RELEASE-%s 1.0 abc against 0.9: %s" % (kind, os.environ["SAY"]))
sys.exit(int(os.environ["CODE"]))
EOF

run() { # SAY CODE KEY args...
    say=$1 code=$2 key=$3
    shift 3
    : > "$tmp/calls"
    : > "$tmp/api.log"
    env ANTHROPIC_API_KEY="$key" ANTHROPIC_BASE_URL="http://127.0.0.1:$port" SAY="$say" CODE="$code" \
        CALLS="$tmp/calls" BENCH_TOOL="$tmp/bench.py" RETRY_SECONDS=0 RETRIES=2 REPO=../.. \
        node agent.ts "$@" > "$tmp/out" 2> "$tmp/err"
    status=$?
}

check() { # NAME command...
    name=$1
    shift
    if "$@"; then
        echo "ok   $name"
    else
        echo "FAIL $name"
        cat "$tmp/out" "$tmp/err" "$tmp/calls"
        failed=1
    fi
}

run YES 0 '' release abc
check 'without a key: speed, then soak, exit 0' \
    [ "$status $(cut -d' ' -f1 "$tmp/calls" | tr '\n' ' ')" = '0 BENCH SOAK ' ]
check 'without a key: nothing is asked' [ ! -s "$tmp/api.log" ]

run NO 1 test-key release abc
check 'a NO stays a NO, and no soak follows' [ "$status $(wc -l < "$tmp/calls")" = '1 1' ]
check 'the model is asked once, without tools' grep -q '"model":"claude-haiku-5-5","tools":0' "$tmp/api.log"
check 'the summary is printed' grep -q '^words' "$tmp/out"
check 'the key does not reach the measurement' grep -q 'key=False' "$tmp/calls"

run '' 1 '' release abc
check 'exit 1 without an answer is an error, not a NO' [ "$status" = 2 ]

run YES 3 '' release abc
check 'a YES from only some roles is UNKNOWN' [ "$status" = 3 ]

run '' 75 '' release abc
check 'a busy host is tried again, then exit 75' [ "$status $(wc -l < "$tmp/calls")" = '75 3' ]

run YES 0 test-key change HEAD~1 HEAD
check 'only listed cases reach the command line' grep -q -- '--cases py-ka,tls-ka$' "$tmp/calls"

run YES 0 '' change HEAD~1 HEAD
check 'without a choice all cases are measured' [ "$(grep -c -- --cases "$tmp/calls")" = 0 ]

check 'the case names are those of host.py' python3 - <<'EOF'
import re, sys
sys.path.insert(0, "../release-bench")
import host
text = open("agent.ts").read()
block = text[text.index("export const CASES"):text.index("// ---- the model")]
sys.exit(sorted(re.findall(r"'([a-z0-9]+-[a-z0-9]+)':", block)) != sorted(host.CASES))
EOF

check 'the rules of the soak' python3 - <<'EOF'
import sys
sys.path.insert(0, "../release-bench")
import judge
def side(ok=100000, bad=None, fds=60, rss=10000, errors=0):
    return {"ok": ok, "bad": bad or {}, "control": {"errors": errors},
            "samples": [{"rss_kb": rss, "shm_kb": 60000, "fds": fds}] * 60}
def says(b, seconds=7200, crashes=()):
    return judge.soak_verdict({"x": {"seconds": seconds, "crashes": list(crashes), "left": [],
                                     "sides": {"a1": side(), "b1": b}}})[0]
assert says(side()) == "yes"
assert says(side(), seconds=60) == "unknown"
assert says(side(bad={"py: 500": 500})) == "no"
assert says(side(bad={"py: 500": 5})) == "yes"
assert says(side(fds=80)) == "no"
assert says(side(rss=30000)) == "no"
assert says(side(errors=3)) == "no"
assert says(side(), crashes=[{"v": "b1", "line": "exited on signal 11"}]) == "no"
assert says(side(), crashes=[{"v": "a1", "line": "exited on signal 11"}]) == "yes"
EOF

exit "$failed"
