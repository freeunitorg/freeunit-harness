#!/usr/bin/env python3
"""gh.py api PATH -- the one thing tools/signals needs of the GitHub CLI: read a path of the API and print it.
gh.py expires -- the end date of the token, as GitHub tells it in a header.
Only GET, only api.github.com. The token stands in the file SIGNALS_TOKEN_FILE and never in a message."""
import json, os, sys, urllib.error, urllib.request

def main(argv):
    ask = argv == ["expires"]
    if ask: argv = ["api", "rate_limit"]
    if len(argv) != 2 or argv[0] != "api" or argv[1].startswith("/") or "://" in argv[1]: sys.exit("gh.py: want: api PATH")
    with open(os.environ["SIGNALS_TOKEN_FILE"], encoding="ascii") as f: token = f.read().strip()
    if not token: sys.exit("gh.py: the token file is empty")
    req = urllib.request.Request("https://api.github.com/" + argv[1], headers={"Accept": "application/vnd.github+json",
                                 "Authorization": "Bearer " + token, "User-Agent": "fu-signals"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            if ask: print("token expires:", r.headers.get("github-authentication-token-expiration") or "no date")
            else: json.dump(json.load(r), sys.stdout)
    except urllib.error.HTTPError as e: sys.exit(f"gh.py: HTTP {e.code}")
    except (OSError, ValueError) as e: sys.exit(f"gh.py: {type(e).__name__}")

main(sys.argv[1:])
