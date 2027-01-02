#!/usr/bin/env python3
"""The journal of defects that our own changes introduced, and the exam on it.

Usage:
    regressions.py check -s <checkout>
        Validate docs/regressions.tsv: columns, unique numbers, and that each
        introducing commit is in the checkout.
    regressions.py fixes -s <checkout> <range>
        For each commit in the range with a "Fixes: <sha>" trailer, check that
        the sha is an ancestor of the commit, and print a journal line for a
        fix that has none yet.  Fill area, shipped_since and guard by hand.
    regressions.py exam -s <checkout> [-o report.json] [sha...]
        For each introducing commit, run the free static checks on the commit
        and on its parent, and print the findings that are new in the commit.
        A person then reads whether a new finding is the defect.  No build, no
        tests, no model.  The work tree is temporary; the checkout is not
        touched.

Only public, fixed defects go into the journal.  A defect that is not fixed, or
is still private, never does.  The journal does not say who wrote a change.
"""
import argparse
import collections
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
JOURNAL = os.path.join(HERE, "..", "docs", "regressions.tsv")
COLUMNS = ("n area introduced fixed_pr shipped_since test_in_intro guard "
           "summary").split()
AREAS = ("process", "ports-shm", "python", "mounts-rights", "config", "other")


def git(src, *args, check=True):
    p = subprocess.run(["git", "-C", src] + list(args), capture_output=True,
                       text=True)
    if check and p.returncode:
        sys.exit("git %s: %s" % (" ".join(args), p.stderr.strip()))
    return p


def read_journal(path):
    rows, errors, header = [], [], False
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            cells = line.split("\t")
            if not header:
                header = True
                if cells != COLUMNS:
                    errors.append("line %d: wrong header" % number)
                continue
            if len(cells) != len(COLUMNS):
                errors.append("line %d: %d columns, not %d"
                              % (number, len(cells), len(COLUMNS)))
                continue
            row = dict(zip(COLUMNS, cells))
            if row["area"] not in AREAS:
                errors.append("line %d: unknown area %s" % (number, row["area"]))
            if row["test_in_intro"] not in ("yes", "no"):
                errors.append("line %d: test_in_intro is yes or no" % number)
            if not re.fullmatch(r"[0-9a-f]{8,40}", row["introduced"]):
                errors.append("line %d: introduced is not a commit id" % number)
            rows.append(row)
    seen = collections.Counter(r["n"] for r in rows)
    errors += ["number %s used twice" % n for n, c in seen.items() if c > 1]
    return rows, errors


def has_commit(src, sha):
    return git(src, "cat-file", "-e", sha + "^{commit}",
               check=False).returncode == 0


def cmd_check(args):
    rows, errors = read_journal(args.journal)
    errors += ["%s: introducing commit %s is not in the checkout"
               % (r["n"], r["introduced"])
               for r in rows if not has_commit(args.source, r["introduced"])]
    for e in errors:
        print(e)
    print("%d rows, %d without a guard, %d errors"
          % (len(rows), sum(r["guard"] == "-" for r in rows), len(errors)))
    return 1 if errors else 0


def cmd_fixes(args):
    rows, _ = read_journal(args.journal)
    known = [r["introduced"] for r in rows]
    number = max((int(r["n"]) for r in rows), default=0)
    bad = 0
    log = git(args.source, "log", "--no-merges",
              "--format=%H%x00%s%x00%(trailers:key=Fixes,valueonly)%x01",
              args.range).stdout
    for entry in log.split("\x01"):
        if not entry.strip():
            continue
        fix, subject, values = entry.strip("\n").split("\x00")
        for value in values.split("\n"):
            if not value.strip():
                continue
            sha = value.split()[0]
            if (not has_commit(args.source, sha)
                    or git(args.source, "merge-base", "--is-ancestor", sha,
                           fix, check=False).returncode):
                print("%s: Fixes: %s is not an earlier commit of this branch"
                      % (fix[:12], sha), file=sys.stderr)
                bad += 1
                continue
            if any(sha.startswith(k) or k.startswith(sha) for k in known):
                continue
            number += 1
            names = git(args.source, "show", "--name-only", "--format=",
                        sha).stdout.split()
            test = any(n.startswith(("test/", "src/test/")) for n in names)
            print("\t".join([str(number), "other", sha[:12], "-", "unreleased",
                             "yes" if test else "no", "-", subject]))
    return 1 if bad else 0


def c_files(src, sha):
    out = git(src, "show", "--name-only", "--diff-filter=AM", "--format=",
              sha).stdout.split()
    return [n for n in out if n.startswith("src/") and n.endswith(".c")
            and not n.startswith("src/test/")]


def run(cmd, cwd, timeout=600):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          timeout=timeout)


def configure(tree):
    if run(["./configure", "--openssl"], tree).returncode:
        return False
    run(["./configure", "python", "--config=python3-config"], tree)
    return run(["make", "build/include/nxt_version.h"], tree).returncode == 0


def compile_flags(tree):
    flags = ["-I", "src", "-I", "build/include", "-std=gnu11",
             "-funsigned-char", "-fno-strict-aliasing", "-fno-strict-overflow",
             "-D_FILE_OFFSET_BITS=64", "-O"]
    py = run(["python3-config", "--includes"], tree)
    return flags + py.stdout.split()


# "file:line:col: warning: message [flag]" of both compilers.
WARNING = re.compile(r"^(src/[^:]+):\d+:\d+: warning: (.*?)(?: \[([^\]]+)\])?$")


def compiler_findings(tree, files, cmd, skipped):
    found = collections.Counter()
    for name in files:
        if not os.path.exists(os.path.join(tree, name)):
            continue
        p = run(cmd + compile_flags(tree) + [name, "-o", os.devnull], tree)
        if p.returncode:
            skipped.add(name)
            continue
        for line in p.stderr.splitlines():
            m = WARNING.match(line)
            if m:
                found[(m[1], m[3] or "", m[2])] += 1
    return found


def astgrep_findings(tree, files, config):
    files = [f for f in files if os.path.exists(os.path.join(tree, f))]
    if not files:
        return collections.Counter()
    p = run(["ast-grep", "scan", "-c", config, "--json=compact"] + files, tree)
    try:
        matches = json.loads(p.stdout)
    except ValueError:
        sys.exit("ast-grep failed: %s" % p.stderr.strip())
    return collections.Counter(
        (m["file"], m["ruleId"], " ".join(m["text"].split())) for m in matches)


def analyze(tree, files, args):
    skipped = set()
    config = os.path.join(os.path.abspath(args.source),
                          "tools", "ast-grep", "sgconfig.yml")
    return {
        "gcc-fanalyzer": compiler_findings(
            tree, files, ["gcc", "-c", "-fanalyzer"], skipped),
        "clang-analyzer": compiler_findings(
            tree, files, ["clang", "--analyze", "-Xclang",
                          "-analyzer-output=text"], skipped),
        "ast-grep": astgrep_findings(tree, files, config),
    }, skipped


def cmd_exam(args):
    for tool in ("gcc", "clang", "ast-grep"):
        if shutil.which(tool) is None:
            sys.exit("exam needs %s on the PATH" % tool)
    rows, errors = read_journal(args.journal)
    if errors:
        sys.exit("\n".join(errors))
    bugs = collections.OrderedDict()
    for r in rows:
        bugs.setdefault(r["introduced"], []).append(r["n"])
    wanted = [s for s in bugs
              if not args.sha or any(s.startswith(a) for a in args.sha)]
    report = []
    with tempfile.TemporaryDirectory(prefix="regr-exam-") as tmp:
        tree = os.path.join(tmp, "tree")
        git(args.source, "worktree", "add", "-q", "--detach", tree, wanted[0])
        try:
            for sha in wanted:
                files = c_files(args.source, sha)
                sides = {}
                skipped = set()
                ok = True
                for side, rev in (("before", sha + "^"), ("after", sha)):
                    git(tree, "checkout", "-q", "-f", rev)
                    git(tree, "clean", "-q", "-fdx")
                    if not configure(tree):
                        ok = False
                        break
                    sides[side], skip = analyze(tree, files, args)
                    skipped |= skip
                item = {"commit": sha, "bugs": bugs[sha], "files": files,
                        "skipped": sorted(skipped), "configured": ok,
                        "new": {}}
                if ok:
                    for tool, after in sides["after"].items():
                        new = after - sides["before"][tool]
                        item["new"][tool] = sorted(new.elements())
                report.append(item)
                print("%s bugs %s: %d files, %d skipped, new: %s" % (
                    sha, ",".join(bugs[sha]), len(files), len(skipped),
                    " ".join("%s=%d" % (t, len(v))
                             for t, v in item["new"].items())
                    or "configure failed"), flush=True)
        finally:
            git(args.source, "worktree", "remove", "--force", tree)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=1)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--journal", default=JOURNAL)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, func in (("check", cmd_check), ("fixes", cmd_fixes),
                       ("exam", cmd_exam)):
        p = sub.add_parser(name)
        p.add_argument("-s", "--source", required=True)
        p.set_defaults(func=func)
        if name == "fixes":
            p.add_argument("range")
        if name == "exam":
            p.add_argument("-o", "--output")
            p.add_argument("sha", nargs="*")
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
