#!/usr/bin/env python3
"""review-pack.py [--repo DIR] BASE HEAD > pack.txt

One file for a review of a FreeUnit change, so that the model does not search:
the commit messages (without
Reviewed-by lines), the diff, and each of these blocks once, whole, from HEAD:
the changed functions, their users, and the functions that added lines call.
Reads git only: no network, no model, nothing is written.
A name used in more than 8 blocks is listed, not included.

build-pack.py is something else: a map of the whole router, not of one change.
"""
import argparse
import re
import subprocess
import sys

MAX = 8


def pack(repo, base, head):
    def git(*a):
        return subprocess.run(("git", "-C", repo) + a, check=True, text=True,
                              errors="replace", stdout=subprocess.PIPE).stdout

    # A block is a function or a table: it ends at a "}" in the first column.
    blocks, text = [], {}
    for f in git("ls-tree", "-r", "--name-only", head, "src").split():
        if not re.match(r"src/(?!test/).*\.c$", f):
            continue
        text[f] = git("show", f"{head}:{f}").split("\n")
        first = 0
        for i, s in enumerate(text[f]):
            if s.startswith("}"):
                body = text[f][first:i + 1]
                name = next((m[1] for m in (re.match(r"(nxt_\w+)\(", x)
                                            for x in body) if m), None)
                if name is None:
                    m = re.search(r"(\w+)(\[[^]]*\])?\s*=\s*\{",
                                  "\n".join(body))
                    name = m[1] if m else "?"
                while first < i and not text[f][first].strip():
                    first += 1
                blocks.append((f, first + 1, i + 1, name))
                first = i + 1

    words = {b: set(re.findall(r"\bnxt_\w+\b", re.sub(
        r"/\*.*?\*/", "", "\n".join(text[b[0]][b[1] - 1:b[2]]), flags=re.S)))
        for b in blocks}

    changed, calls, f = [], set(), None
    for s in git("diff", "-U0", base, head, "--", "src").split("\n"):
        if s.startswith("+++ "):
            f = s[6:]
        elif s.startswith("@@") and f in text:
            m = re.search(r"\+(\d+)(?:,(\d+))?", s)
            a = int(m[1])
            z = a + int(m[2] or 1)
            changed += [b for b in blocks if b[0] == f and b[1] < z
                        and a <= b[2] and b not in changed]
        elif s.startswith("+") and f in text:
            calls.update(re.findall(r"\b(nxt_\w+)\(", s))

    names = {b[3] for b in changed if b[3] != "?"}
    take, listed = list(changed), []
    for n in sorted(names):
        users = [b for b in blocks if n in words[b] and b[3] != n]
        if len(users) > MAX:
            listed.append((n, users))
        else:
            take += [b for b in users if b not in take]
    take += [b for b in blocks if b[3] in calls and b not in take]

    # Another reviewer's sign-off would steer this one.
    log = re.sub(r"(?im)^Reviewed-by:.*\n", "",
                 git("log", "--reverse", "--format=%h %s%n%n%b",
                     f"{base}..{head}"))
    out = ["===== COMMITS\n" + log,
           "===== DIFF\n" + git("diff", base, head),
           f"===== BLOCKS from {head}: changed, their users, what new lines call"]
    for f, a, z, n in sorted(take):
        out.append(f"\n----- {f}:{a}-{z} {n}")
        out.append("\n".join(f"{i} {text[f][i - 1]}" for i in range(a, z + 1)))
    for n, u in listed:
        out.append(f"\n----- users of {n}, not included: " + ", ".join(
            f"{b[0]}:{b[1]} {b[3]}" for b in u))
    return "\n".join(out) + "\n"


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", default=".", help="git checkout (default: .)")
    p.add_argument("base")
    p.add_argument("head")
    args = p.parse_args()
    sys.stdout.write(pack(args.repo, args.base, args.head))


if __name__ == "__main__":
    main()
