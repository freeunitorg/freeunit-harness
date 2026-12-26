#!/usr/bin/env python3
"""repro-loop.py -- run a reproducer many times and say how often it fails.

A long investigation waits more than it thinks. This script does the waiting:
it runs one command again and again, keeps the evidence of the failed runs and
prints one short summary, so that no model or person watches the loop.

USAGE
  tools/repro-loop.py [options] -- CMD [ARG...]

  CMD runs in its own empty directory and its own process group. The directory
  is also in $REPRO_DIR, the number of the run in $REPRO_RUN. A relative path
  to CMD or to an argument is relative to where you started the loop only if
  it names an existing file or directory.

  -n N             runs (default 10)
  --stop-after K   stop after K failed runs
  --timeout SEC    a run longer than this is a hang (default 120)
  --fail-regex RE  the run failed if RE is in its output or in a *log file of
                   its directory (default: "exited on signal [0-9]+")
  --binary PATH    executable for the stacks: cores of a crash, and the live
                   processes of a hang
  --core-dir DIR   where a piped core_pattern leaves the cores; the new cores
                   of --binary are copied into the run directory (default:
                   /var/lib/apport/coredump when the pipe is apport)
  --out DIR        result directory (default run/repro/<date-time>); it must
                   not exist

A run fails if CMD exits non-zero, hangs, leaves a core file in its directory,
or matches --fail-regex. Passed runs are deleted, failed runs are kept with
output.txt, the cores and stack-*.txt. summary.json and the last lines of the
output have the counts, grouped by signature.

apport keeps only 5 cores for each user and removes the oldest one, so a crash
loop destroys earlier evidence. Before the first run the loop copies the cores
that are already in the core directory into OUT/earlier-cores.

When gdb may not attach to a hung process (kernel.yama.ptrace_scope), the
processes are ended with SIGABRT and the stacks come from their cores.

Exit status: 0 no run failed, 1 at least one failed, 2 the loop itself could
not run.
"""

import argparse
import json
import os
import re
import resource
import shutil
import signal
import subprocess
import sys
import time

DEFAULT_REGEX = r"exited on signal [0-9]+"
APPORT_CORES = "/var/lib/apport/coredump"
NO_ATTACH = re.compile(r"Could not attach|ptrace: Operation not permitted")


def core_pattern():
    try:
        with open("/proc/sys/kernel/core_pattern") as f:
            return f.read().strip()
    except OSError:
        return ""


def group_pids(pgid):
    pids = []
    for name in os.listdir("/proc") if os.path.isdir("/proc") else []:
        if name.isdigit():
            try:
                if os.getpgid(int(name)) == pgid:
                    pids.append(int(name))
            except OSError:
                pass
    return sorted(pids)


def gdb(args):
    try:
        return subprocess.run(
            ["gdb", "-batch", "-nx"] + args,
            capture_output=True, text=True, errors="replace", timeout=60,
        ).stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        return "gdb failed: %s\n" % e


def frames(backtrace, limit=4):
    """Function names of the first frames of a gdb backtrace."""
    names = re.findall(
        r"^#\d+\s+(?:0x[0-9a-f]+ in )?([A-Za-z_][\w.]*) \(", backtrace, re.M)
    return "<".join(names[:limit])


def find_cores(directory):
    found = []
    for root, _, files in os.walk(directory):
        found += [os.path.join(root, f) for f in files
                  if (f == "core" or f.startswith("core."))
                  and not f.endswith((".py", ".pyc", ".txt"))]
    return sorted(found)


def piped_cores(core_dir, binary):
    """Cores of binary in core_dir.  apport names them after the path."""
    if not core_dir or not binary:
        return set()
    name = "core." + os.path.realpath(binary).replace("/", "_").replace(".", "_")
    try:
        return {os.path.join(core_dir, f) for f in os.listdir(core_dir)
                if f.startswith(name + ".")}
    except OSError:
        return set()


def save_earlier_cores(core_dir, out):
    """Copy the user's cores before new crashes push them out."""
    try:
        paths = [e.path for e in os.scandir(core_dir)
                 if e.name.startswith("core.") and e.is_file()
                 and e.stat().st_uid == os.getuid()]
    except OSError:
        return 0
    if not paths:
        return 0
    saved = os.path.join(out, "earlier-cores")
    os.makedirs(saved)
    for path in paths:
        shutil.copy2(path, saved)
    return len(paths)


def running(pgid):
    """Processes of the group that are not zombies."""
    alive = []
    for pid in group_pids(pgid):
        try:
            with open("/proc/%d/stat" % pid) as f:
                if f.read().rsplit(")", 1)[1].split()[0] != "Z":
                    alive.append(pid)
        except (OSError, IndexError):
            pass
    return alive


def abort_group(pgid, core_dir, binary):
    """End the group with SIGABRT and wait until its cores are written."""
    try:
        os.killpg(pgid, signal.SIGABRT)
    except OSError:
        return
    deadline = time.monotonic() + 60
    sizes = None
    while time.monotonic() < deadline:
        time.sleep(0.5)
        now = {}
        for path in piped_cores(core_dir, binary):
            try:
                now[path] = os.path.getsize(path)
            except OSError:
                pass
        if not running(pgid) and now == sizes:
            return
        sizes = now


def match_logs(directory, output, regex):
    paths = [output]
    for root, _, files in os.walk(directory):
        paths += [os.path.join(root, f) for f in files if f.endswith("log")]
    for path in paths:
        try:
            with open(path, errors="replace") as f:
                for line in f:
                    m = regex.search(line)
                    if m:
                        return m.group(0)
        except OSError:
            pass
    return None


def kill_group(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except OSError:
        pass


def one_run(cmd, directory, number, args, regex):
    os.makedirs(directory)
    os.chmod(directory, 0o777)  # unitd writes as another user when root
    output = os.path.join(directory, "output.txt")
    env = dict(os.environ, REPRO_DIR=directory, REPRO_RUN=str(number))
    reasons = []
    signature = []
    old_cores = piped_cores(args.core_dir, args.binary)

    with open(output, "w") as out:
        p = subprocess.Popen(cmd, cwd=directory, env=env, stdout=out,
                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             start_new_session=True)

        try:
            status = p.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            status = None
            reasons.append("hang")
            if args.binary:
                denied = False
                for pid in running(p.pid):
                    bt = gdb(["-p", str(pid), "-ex", "thread apply all bt"])
                    if NO_ATTACH.search(bt) or "#0 " not in bt:
                        denied = True
                        continue
                    with open("%s/stack-%d.txt" % (directory, pid), "w") as f:
                        f.write(bt)
                if denied:
                    print("note: gdb could not attach, ending run %d with "
                          "SIGABRT to get cores" % number, flush=True)
                    abort_group(p.pid, args.core_dir, args.binary)
        finally:
            kill_group(p.pid)

        p.wait()

    if status is not None and status != 0:
        reasons.append("exit %d" % status)

    hit = match_logs(directory, output, regex)
    if hit:
        reasons.append(hit)

    new_cores = piped_cores(args.core_dir, args.binary) - old_cores
    for i, path in enumerate(sorted(new_cores)):
        try:
            shutil.copyfile(path, "%s/core.%d" % (directory, i + 1))
        except OSError as e:
            print("note: cannot copy %s: %s" % (path, e), flush=True)

    for core in find_cores(directory):
        reasons.append("core")
        if args.binary:
            bt = gdb([args.binary, core, "-ex", "bt"])
            name = "%s/stack-%s.txt" % (directory, os.path.basename(core))
            with open(name, "w") as f:
                f.write(bt)
            # gdb prints the frame once when it loads the core, then in bt
            top = frames(bt[max(bt.rfind("\n#0 "), 0):])
            if top and "hang" not in reasons:
                signature.append(top)

    if not reasons:
        return None

    if signature:
        return " | ".join(sorted(set(signature)))
    return " | ".join(sorted(set(reasons) - ({"core"} if len(set(reasons)) > 1 else set())))


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-n", type=int, default=10)
    ap.add_argument("--stop-after", type=int, default=0)
    ap.add_argument("--timeout", type=float, default=120)
    ap.add_argument("--fail-regex", default=DEFAULT_REGEX)
    ap.add_argument("--binary")
    ap.add_argument("--core-dir")
    ap.add_argument("--out")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)

    cmd = args.cmd[1:] if args.cmd[:1] == ["--"] else args.cmd
    if not cmd or args.n < 1:
        ap.error("need a command after -- and -n of at least 1")
    cmd = [os.path.abspath(a) if os.path.exists(a) else a for a in cmd]

    if args.binary:
        args.binary = os.path.abspath(args.binary)
        if not os.path.isfile(args.binary):
            ap.error("no such binary: %s" % args.binary)
        if not shutil.which("gdb"):
            ap.error("--binary needs gdb")

    out = os.path.abspath(
        args.out or os.path.join("run", "repro", time.strftime("%Y%m%d-%H%M%S")))
    if os.path.exists(out):
        ap.error("result directory exists: %s" % out)
    os.makedirs(out)

    pattern = core_pattern()
    if pattern.startswith("|") and not args.core_dir and "apport" in pattern:
        args.core_dir = APPORT_CORES
    if args.core_dir:
        try:
            saved = save_earlier_cores(args.core_dir, out)
        except OSError as e:
            print("repro-loop: cannot save the earlier cores: %s" % e,
                  file=sys.stderr)
            return 2
        if saved:
            print("note: copied %d earlier cores to %s/earlier-cores" % (saved, out))
    if pattern.startswith("|") and args.core_dir and args.binary:
        print("note: cores of %s are copied from %s, the originals stay there"
              % (args.binary, args.core_dir), flush=True)
    elif pattern.startswith("|"):
        print("note: core_pattern is a pipe, cores will not be in the run "
              "directory (see coredumpctl): %s" % pattern, flush=True)

    _, hard = resource.getrlimit(resource.RLIMIT_CORE)
    resource.setrlimit(resource.RLIMIT_CORE, (hard, hard))
    if hard == 0:
        print("note: the hard core limit is 0, there will be no cores")

    regex = re.compile(args.fail_regex)
    failed = {}
    runs = 0
    start = time.monotonic()

    for number in range(1, args.n + 1):
        directory = os.path.join(out, "run-%03d" % number)
        try:
            signature = one_run(cmd, directory, number, args, regex)
        except OSError as e:
            print("repro-loop: cannot run: %s" % e, file=sys.stderr)
            return 2
        runs += 1

        if signature is None:
            shutil.rmtree(directory, ignore_errors=True)
        else:
            failed.setdefault(signature, []).append(number)
            print("run %d failed: %s" % (number, signature), flush=True)

        if args.stop_after and sum(map(len, failed.values())) >= args.stop_after:
            break

    count = sum(map(len, failed.values()))
    summary = {
        "command": cmd,
        "runs": runs,
        "failed": count,
        "signatures": failed,
        "seconds": round(time.monotonic() - start, 1),
    }
    with open(os.path.join(out, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")

    print("failed %d of %d runs, %s" % (count, runs, out))
    for signature, numbers in sorted(failed.items(), key=lambda x: -len(x[1])):
        print("  %d x %s" % (len(numbers), signature))

    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())
