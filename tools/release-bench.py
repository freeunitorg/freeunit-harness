#!/usr/bin/env python3
"""release-bench.py -- is the release candidate slower than the last release?

Usage:
  tools/release-bench.py CANDIDATE [--base TAG] [--roles "lab alpine"]
  tools/release-bench.py --check CANDIDATE
  tools/release-bench.py --judge SUMMARY.json
  tools/release-bench.py CANDIDATE --soak MINUTES

CANDIDATE is a commit, a branch, a tag or pr/N of freeunitorg/freeunit. The
base is the highest release tag below the version of the candidate.

The run measures 20 cases on every role of RELEASE_BENCH_ROLES (run/lab.env) in
parallel: static files, PHP, Python, new connections, large bodies, TLS, proxy
and WebSocket. A case that is not clear is measured again with twice the
rounds. Then the application restarts and the configuration reloads under load.
How a case is judged, and the limits: tools/release-bench/judge.py.

The last line of the output is the answer:
  YES      nothing is slower beyond the noise, and nothing crashed    exit 0
  NO       a case is slower on two passes, or the candidate crashed   exit 1
  UNKNOWN  a case was not measured well enough to say                 exit 3
Other exits: 75 a host was busy and nothing was decided, 2 a usage error.

--check runs nothing. It exits 0 when a full run with the answer YES exists for
the server code of CANDIDATE: the same commit, or one with the same src, auto
and configure, so a last change of the changelog needs no new run. Run it
right before the tag.

--soak runs no cases. It loads the base and the candidate side by side for that
long, with reloads and restarts, and answers YES, NO or UNKNOWN by the rules of
judge.soak_verdict(). Its file is soak.json, so it never counts for --check.

  --record DIR    also write one fu-bench/1 record per host under DIR/<commit>/.
                  A host needs <ROLE>_BENCH_LABEL, its public name, or it is left out.
  --rounds N      rounds of the first pass (default 12)
  --cases A,B     only these cases; the answer does not count for --check
  --wait MIN      how long to wait for the bench lock of a host (default 60)
  --role local    measure on this machine, without ssh
Results stay in run/release-bench/. The hosts need git, python3, oha, taskset
and what FreeUnit, Python and PHP need to build, or an image that has them.
Not covered: Drupal, Node.js, Java, Go, Ruby, Perl, Wasm, compression, njs,
OpenTelemetry, more than one router thread.
"""
import argparse
import concurrent.futures
import json
import os
import re
import shlex
import socket
import subprocess as sp
import sys
import tarfile
import io
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(TOOLS)
KIT = TOOLS + "/release-bench"
sys.path.insert(0, KIT)
import host as kit  # noqa: E402
import judge  # noqa: E402

RESULTS = os.environ.get("RELEASE_BENCH_RESULTS") or HARNESS + "/run/release-bench"
BUSY = 75
EXITS = {"yes": 0, "no": 1, "unknown": 3}
RELEASE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
SERVER_CODE = ("src", "auto", "configure")
FULL_ROUNDS = 12


def die(text, code=2):
    print("release-bench: " + text, file=sys.stderr)
    sys.exit(code)


def say(text):
    print("release-bench: " + text, file=sys.stderr, flush=True)


def lab(key):
    """One value from the environment or run/lab.env, by the shared reader."""
    script = 'LAB_HARNESS=$1; . "$1/tools/lib/env.sh"; lab_env_get "$2"'
    r = sp.run(["sh", "-c", script, "sh", HARNESS, key], stdout=sp.PIPE, text=True, check=True)
    return r.stdout.strip()


# ---- revisions --------------------------------------------------------------

class Repo:
    """A small local store that holds only the commits a run needs."""

    def __init__(self, url):
        self.url, self.dir = url, RESULTS + "/repo.git"
        if not os.path.isdir(self.dir):
            os.makedirs(RESULTS, exist_ok=True)
            sp.run(["git", "init", "-q", "--bare", self.dir], check=True)

    def git(self, *args, check=True):
        return sp.run(["git", "--git-dir", self.dir, *args], check=check, text=True,
                      stdout=sp.PIPE, stderr=None if check else sp.DEVNULL)

    def resolve(self, name):
        """A name as a full commit hash, fetched."""
        ref = re.sub(r"^pr/(\d+)$", r"refs/pull/\1/head", name)
        r = self.git("fetch", "-q", "--depth", "1", self.url, ref, check=False)
        if r.returncode:
            die(f"cannot fetch {name} (a commit needs its full 40 digits)")
        return self.git("rev-parse", "FETCH_HEAD^{commit}").stdout.strip()

    def version(self, sha):
        text = self.git("show", sha + ":version").stdout
        return re.search(r"^NXT_VERSION=(\S+)", text, re.M).group(1)

    def last_release(self, version):
        """The highest release tag below version."""
        out = self.git("ls-remote", "--tags", "--refs", self.url).stdout
        tags = [m.group(0) for m in
                (RELEASE.match(x.rsplit("/", 1)[1]) for x in out.splitlines()
                 if x.count("/") == 2) if m]
        below = [t for t in tags if key(t) < key(version)]
        if not below:
            die("no release tag below " + version)
        return max(below, key=key)

    def same_server(self, a, b):
        return a == b or not self.git("diff", "--quiet", a, b, "--", *SERVER_CODE,
                                      check=False).returncode


def key(version):
    m = RELEASE.match(version)
    if not m:
        die("not a release version: " + version)
    return tuple(map(int, m.groups()))


# ---- one host ---------------------------------------------------------------

class Host:
    def __init__(self, role):
        self.role = role
        up = role.upper()
        self.local = role == "local"
        if not self.local:
            r = sp.run([TOOLS + "/hosts", "ssh", role], stdout=sp.PIPE, text=True)
            self.target = r.stdout.strip()
            if r.returncode or not self.target:
                die(f"no host for the role {role}; see tools/hosts list")
        self.image = lab(up + "_BENCH_IMAGE")
        self.php = lab(up + "_BENCH_PHP")
        self.dir = lab(up + "_BENCH_DIR")
        self.oha = lab(up + "_BENCH_OHA") or lab("OHA") or "/usr/local/bin/oha"
        self.label = lab(up + "_BENCH_LABEL")

    def sh(self, script, data=None, check=True):
        cmd = ["sh", "-c", script]
        if not self.local:
            cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", self.target,
                   "sh -c " + shlex.quote(script)]
        return sp.run(cmd, input=data, stdout=sp.PIPE, check=check).stdout

    def run(self, job, run_id):
        """Start host.py detached, wait for it, return its result or None."""
        root = self.dir or self.sh('printf %s "$HOME"').decode() + "/release-bench"
        run = f"{root}/runs/{run_id}"
        job = {**job, "dir": root, "image": self.image, "php": self.php,
               "oha": self.oha}
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            tar.add(KIT, "kit", filter=lambda t: None if "__pycache__" in t.name else t)
            tar.add(TOOLS + "/bench_slot.py", "kit/bench_slot.py")
            info, text = tarfile.TarInfo("job.json"), json.dumps(job).encode()
            info.size = len(text)
            tar.addfile(info, io.BytesIO(text))
        q = shlex.quote
        self.sh(f"mkdir -p {q(run)} && tar x -C {q(run)}", buf.getvalue())
        # Detached, so a dropped connection does not end the measurement.
        self.sh(f"cd {q(run)} && nohup python3 kit/host.py job.json >log 2>&1 </dev/null &")
        seen, failures = 0, 0
        while True:
            time.sleep(5)
            try:
                out = self.sh(f"cd {q(run)} && tail -n +{seen + 1} log && "
                              "if [ -f exit ]; then printf '\\nEXIT %s\\n' \"$(cat exit)\"; fi")
                failures = 0
            except sp.CalledProcessError:
                failures += 1
                if failures > 24:
                    say(f"{self.role}: no connection for two minutes; the run is in {run}")
                    return None, 1
                continue
            text = out.decode(errors="replace")
            text, _, status = text.partition("\nEXIT ")
            lines = text.splitlines()
            seen += len(lines)
            for line in lines:
                say(f"{self.role}: {line}")
            if status:
                break
        if int(status) != 0:
            return None, int(status)
        return json.loads(self.sh(f"cat {q(run)}/result.json")), 0


# ---- the answer -------------------------------------------------------------

def report(s):
    """Print the table and the answer of a summary. Returns the exit code."""
    answer, reasons, notes = judge.verdict(s["hosts"], s["cases"])
    print("%s (%s) against %s (%s)" % (s["version"], s["candidate"][:12],
                                       s["base_name"], s["base"][:12]))
    for role, h in s["hosts"].items():
        print(f"\n{role}: percent, the median with its 95% interval")
        print("%-11s %-8s %6s  %-17s %6s %s" % ("case", "metric", "A/B", "", "noise", "rounds"))
        for case, r in judge.judge_host(h["rows"], h["metric"]).items():
            if r["rounds"]:
                print("%-11s %-8s %+6.2f  [%+6.2f, %+6.2f] %+6.2f %4d  %s" % (
                    case, r["metric"], r["delta"], r["low"], r["high"], r["noise"],
                    r["rounds"], "" if r["state"] == "clear" else r["state"]))
        for side, name in (("a1", s["base_name"]), ("b1", s["version"])):
            runs = [r for r in h["restart"] if r["v"] == side]
            crashed = sum(c["v"] == side for c in h["crashes"])
            print(f"restarts under load, {name}: {len(runs)} runs, "
                  f"{sum(r['reloads'] for r in runs)} reloads, "
                  f"{sum(bool(r['errors']) for r in runs)} runs with errors, "
                  f"{crashed} crashes in all")
    for title, lines in (("Reasons", reasons), ("Notes", notes)):
        if lines:
            print("\n%s:" % title)
            for line in lines:
                print("  " + line)
    if not s["full"]:
        print("\nA partial run: it does not count for --check.")
    word = {"yes": "YES, no slowdown beyond the noise", "no": "NO, do not tag",
            "unknown": "UNKNOWN, look at the reasons"}[answer]
    print(f"\nRELEASE-BENCH {s['version']} {s['candidate'][:12]} against "
          f"{s['base_name']}: {word}")
    return EXITS[answer]


def report_soak(s):
    """Print the table and the answer of a soak. Returns the exit code."""
    answer, reasons, notes = judge.soak_verdict(s["hosts"])
    print("soak of %s (%s) against %s (%s)" % (s["version"], s["candidate"][:12],
                                               s["base_name"], s["base"][:12]))
    for role, h in s["hosts"].items():
        print(f"\n{role}: {h['libc']}, {h['arch']}, {h['seconds']} s")
        print("%-10s %10s %6s %8s %8s %5s %8s %8s" % (
            "side", "answered", "lost", "rss_kb", "shm_kb", "fds", "reloads", "restarts"))
        for side, name in (("a1", s["base_name"]), ("b1", s["version"])):
            x = h["sides"][side]
            print("%-10s %10d %6d %8s %8s %5s %8d %8d" % (
                name, x["ok"], sum(x["bad"].values()),
                *(judge.level(x["samples"], k) for k in ("rss_kb", "shm_kb", "fds")),
                x["control"].get("reloads", 0), x["control"].get("restarts", 0)))
    for title, lines in (("Reasons", reasons), ("Notes", notes)):
        if lines:
            print("\n%s:" % title)
            for line in lines:
                print("  " + line)
    word = {"yes": "YES", "no": "NO", "unknown": "UNKNOWN, look at the reasons"}[answer]
    print(f"\nRELEASE-SOAK {s['version']} {s['candidate'][:12]} against "
          f"{s['base_name']}: {word}")
    return EXITS[answer]


def records(s, labels, tree, when):
    """One fu-bench/1 record per host that has a public label."""
    soak = "soak" in s
    for role, h in s["hosts"].items():
        if not labels.get(role):
            say(f"{role}: no {role.upper()}_BENCH_LABEL, no record")
            continue
        cases = []
        if soak:
            answer = judge.soak_host(h)[0]
            crashes = len([c for c in h["crashes"] if c["v"] == "b1"])
            errors = sum(h["sides"]["b1"]["bad"].values())
            for key in ("rss_kb", "shm_kb", "fds"):
                a, b = (judge.level(h["sides"][v]["samples"], key) for v in ("a1", "b1"))
                if a is not None and b is not None:
                    cases.append({"case": "router", "metric": key, "better": "lower",
                                  "base": a, "commit": b,
                                  "delta": round(100 * (b / a - 1), 2) if a else None,
                                  "low": None, "high": None})
        else:
            answer = judge.verdict({role: h}, s["cases"])[0]
            crashes = len([c for c in h["crashes"] if c["v"] == "b1"])
            errors = len([e for e in h["errors"] if e["v"] == "b1"])
            for case, r in judge.judge_host(h["rows"], h["metric"]).items():
                if not r["rounds"]:
                    continue
                last = max(x["pass"] for x in h["rows"] if x["case"] == case)
                rows = [x for x in h["rows"] if x["case"] == case and x["pass"] == last]
                a, b = (judge.st.median([x[r["metric"]] for x in rows if x["v"] in v])
                        for v in (("a1", "a2"), ("b1",)))
                cases.append({"case": case, "metric": r["metric"], "better": "lower",
                              "base": round(a, 3), "commit": round(b, 3),
                              **{k: round(r[k], 2) if abs(r[k]) < 1e9 else None
                                 for k in ("delta", "low", "high")}})
        suite = "soak" if soak else "release"
        yield labels[role], suite, {
            "format": "fu-bench/1", "commit": s["candidate"], "base": s["base"],
            "base_name": s["base_name"], "src_tree": tree,
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", when), "host": labels[role],
            "arch": h.get("arch"), "libc": h.get("libc"), "suite": suite,
            "rounds": 0 if soak else s["rounds"], "state": "ok" if s["full"] or soak else "partial",
            "answer": answer, "cases": cases, "crashes": crashes, "errors": errors,
            "wrong_bodies": 0,
            "note": "%s of %s against %s: %s on this host." % (
                "Soak" if soak else "Release check", s["version"], s["base_name"], answer)}


def write_records(s, directory, labels, tree):
    when = time.gmtime()
    for label, suite, record in records(s, labels, tree, when):
        folder = f"{directory}/{s['candidate'][:12]}"
        os.makedirs(folder, exist_ok=True)
        path = f"{folder}/{time.strftime('%Y%m%dT%H%M%SZ', when)}-{label}-{suite}.json"
        with open(path, "x") as f:  # a record never changes
            json.dump(record, f, indent=1)
            f.write("\n")
        say("record " + path)


def check(repo, sha):
    """Exit code of --check: 0 when a full YES covers the server code of sha."""
    found = []
    for name in sorted(os.listdir(RESULTS), reverse=True):
        path = f"{RESULTS}/{name}/summary.json"
        if os.path.isfile(path):
            with open(path) as f:
                s = json.load(f)
            if not s["full"]:
                continue
            if s["candidate"] != sha:
                if repo.git("cat-file", "-e", s["candidate"], check=False).returncode:
                    repo.resolve(s["candidate"])
                if not repo.same_server(s["candidate"], sha):
                    continue
            found.append((name, s))
    if not found:
        print(f"CHECK {sha[:12]}: no full run for this server code")
        return 1
    name, s = found[0]  # the newest run decides
    answer = judge.verdict(s["hosts"], s["cases"])[0]
    print(f"CHECK {sha[:12]}: {answer.upper()} from run {name} "
          f"({s['version']} against {s['base_name']}, {', '.join(s['hosts'])})")
    return EXITS[answer]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("candidate", nargs="?")
    ap.add_argument("--base")
    ap.add_argument("--roles", "--role", default=None)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--judge", metavar="SUMMARY")
    ap.add_argument("--soak", type=int, metavar="MINUTES")
    ap.add_argument("--record", metavar="DIR")
    ap.add_argument("--rounds", type=int, default=FULL_ROUNDS)
    ap.add_argument("--restarts", type=int, default=8)
    ap.add_argument("--cases")
    ap.add_argument("--wait", type=int, default=60)
    ap.add_argument("--busy", type=int, default=10, help="percent of CPU in use that is quiet")
    ap.add_argument("--server-cpu", default="0")
    ap.add_argument("--load-cpu", default="1")
    a = ap.parse_args()
    if a.judge:
        with open(a.judge) as f:
            s = json.load(f)
        return report_soak(s) if "soak" in s else report(s)
    if not a.candidate:
        ap.error("no candidate")
    if a.soak is not None and a.soak < 1:
        ap.error("--soak needs at least a minute")
    if a.rounds < 6:
        ap.error("fewer than 6 rounds give no interval")
    cases = a.cases.split(",") if a.cases else kit.CASES
    if set(cases) - set(kit.CASES):
        ap.error("unknown cases; known: " + " ".join(kit.CASES))
    repo = Repo(lab("REPO_URL") or "https://github.com/freeunitorg/freeunit.git")
    sha = repo.resolve(a.candidate)
    if a.check:
        return check(repo, sha)
    roles = (a.roles or lab("RELEASE_BENCH_ROLES")).split()
    if not roles:
        die("no roles: set RELEASE_BENCH_ROLES in run/lab.env, or pass --roles")
    hosts = [Host(r) for r in roles]
    version = repo.version(sha)
    base_name = a.base or repo.last_release(version)
    base = repo.resolve(base_name)
    run_id = time.strftime("%Y%m%d-%H%M%S-") + sha[:12]
    say(f"{version} {sha[:12]} against {base_name} {base[:12]} on {', '.join(roles)}, run {run_id}")
    job = {"base": base, "candidate": sha, "repo": repo.url, "cases": cases,
           "rounds": a.rounds, "restarts": a.restarts, "wait": 60 * a.wait, "busy": a.busy,
           "server_cpu": a.server_cpu, "load_cpu": a.load_cpu,
           "soak": 60 * a.soak if a.soak else 0,
           "owner": f"release-bench {version} {sha[:12]} from {socket.gethostname()}"}
    with concurrent.futures.ThreadPoolExecutor(len(hosts)) as pool:
        done = dict(zip(roles, pool.map(lambda h: h.run(job, run_id), hosts)))
    summary = {"version": version, "candidate": sha, "base_name": base_name, "base": base,
               "cases": cases, "roles": roles,
               "full": (set(cases) == set(kit.CASES) and a.rounds >= FULL_ROUNDS
                        and a.restarts >= 8 and "local" not in roles
                        and all(r for r, _ in done.values())),
               "hosts": {role: r for role, (r, _) in done.items() if r}}
    name = "summary.json"
    if a.soak:  # another name, so --check never reads it
        name, summary["soak"], summary["full"] = "soak.json", 60 * a.soak, False
    summary["rounds"] = a.rounds
    out = f"{RESULTS}/{run_id}" + ("-soak" if a.soak else "")
    os.makedirs(out)
    with open(f"{out}/{name}", "w") as f:
        json.dump(summary, f)
    failed = {role: code for role, (r, code) in done.items() if not r}
    for role, code in failed.items():
        say(f"{role}: no result, exit {code}")
    show = report_soak if a.soak else report
    code = show(summary) if summary["hosts"] else 1
    if a.record and summary["hosts"]:
        write_records(summary, a.record, {h.role: h.label for h in hosts},
                      repo.git("rev-parse", sha + ":src").stdout.strip())
    if failed and code != 1 or not summary["hosts"]:
        code = BUSY if BUSY in failed.values() else 3
        print("The answer needs every role: run it again.")
    return code


if __name__ == "__main__":
    sys.exit(main())
