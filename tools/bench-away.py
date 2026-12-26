#!/usr/bin/env python3
"""bench-away.py -- a benchmark session on a machine rented for a few hours.

Usage:
  bench-away.py pack --repo DIR --oha FILE --out BUNDLE NAME=REF...
  bench-away.py run  HOST BUNDLE [--plan full|quick] [--hours H] [--results DIR]
  bench-away.py host --disposable [--plan ...] [--hours H]      (run starts this one)

pack is for the evening before. It builds every NAME=REF of the server on this
machine and puts the binaries, their sources, oha and the kit into one file. The
machine must be the system that the rented one will have: the same distribution,
release and architecture. The plan full reads the names base and head (the A/B)
and, when they are there, h2base and h2 (a tree with --h2).

run copies the bundle to HOST (an ssh target, root or a user with sudo), starts the session, follows
its log, brings the results back and checks them. A lost connection does not end
the session; the same command again goes on with it. It never creates or deletes a
machine: the last line reminds you to delete it.

The session changes sysctls and the CPU frequency and does not set them back, so it
wants --disposable, which run passes on. Never point it at a machine that you keep.
When the time of --hours is nearly over, the stages that are left are skipped.
host --no-profile leaves out the perf stages, for a container that may not use perf.

Docs: docs/perf/bench-away.md
"""
import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess as sp
import sys
import tarfile
import tempfile
import time

HERE = os.path.dirname(os.path.realpath(__file__))
FAR = "/srv/fu-away"
PACKAGES = ("python3 curl openssl strace util-linux libssl3 zlib1g "
            "gcc make libssl-dev zlib1g-dev libnghttp2-dev libnghttp2-14")
KIT = ("bench_slot.py", "bench-away.py", "perf-lab/scaling")
SCALING = "kit/perf-lab/scaling"


def say(text):
    print(time.strftime("%H:%M:%S ") + text, flush=True)


def system():
    with open("/etc/os-release") as f:
        d = dict(x.rstrip("\n").split("=", 1) for x in f if "=" in x)
    return f"{d.get('ID', '')} {d.get('VERSION_ID', '')} {platform.machine()}".replace('"', "")


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def write(path, text):
    """Returns whether the kernel took the value."""
    try:
        with open(path, "w") as f:
            f.write(text)
        return True
    except OSError:
        return False


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ---- pack ---------------------------------------------------------------------

def build(root, name, jobs):
    """Build root/src/NAME.tar into root/trees/NAME; only what a run needs stays."""
    tree = f"{root}/build/{name}"
    shutil.rmtree(tree, ignore_errors=True)
    os.makedirs(tree)
    sp.run(["tar", "-xf", f"{root}/src/{name}.tar", "-C", tree], check=True)
    if name == "h2":
        # The server closes a connection after 1000 requests, and oha counts the
        # streams that were open then as errors. HTTP/1 does not read this limit.
        for f in ("h", "c"):
            path = f"{tree}/src/nxt_h2proto.{f}"
            text = read(path)
            with open(path, "w") as out_file:
                out_file.write(re.sub(r"(?m)^(#define NXT_H2P_MAX_REQUESTS +)\S.*", r"\g<1>1000000000",
                                      text) + "\n")
    env = {**os.environ, "SRC": tree, "CAPP": f"{root}/{SCALING}/capp.c", "LOGDIR": tree,
           "JOBS": str(jobs), "CONF_ARGS": "--openssl" + (" --h2" if name == "h2" else "")}
    if shutil.which("ccache"):
        env["PATH"] = "/usr/lib/ccache:" + env["PATH"]
    if sp.run(["sh", f"{root}/{SCALING}/build-tree.sh"], env=env).returncode:
        sys.exit(f"the build of {name} failed:\n" + read(tree + "/make.log")[-3000:]
                 + read(tree + "/conf.log")[-1000:])
    out = f"{root}/trees/{name}"
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out + "/build/sbin")
    for f in ("build/sbin/unitd", "build/lab_capp"):
        shutil.copy2(f"{tree}/{f}", f"{out}/{f}")
    shutil.copy2(f"{root}/src/{name}.sha", out + "/.sha")
    shutil.rmtree(tree)


def cmd_pack(a):
    if not {"base", "head"} <= {x.partition("=")[0] for x in a.trees}:
        sys.exit("the plan needs base=REF and head=REF")
    with tempfile.TemporaryDirectory(prefix="fu-away-") as d:
        os.makedirs(d + "/src")
        for part in KIT:
            os.makedirs(os.path.dirname(f"{d}/kit/{part}"), exist_ok=True)
            copy = shutil.copytree if os.path.isdir(f"{HERE}/{part}") else shutil.copy2
            copy(f"{HERE}/{part}", f"{d}/kit/{part}")
        shutil.copy2(a.oha, d + "/oha")
        os.chmod(d + "/oha", 0o755)  # a shared folder or a download may drop the mode
        for item in a.trees:
            name, _, ref = item.partition("=")
            if not re.fullmatch(r"[A-Za-z0-9]+", name) or not ref:
                sys.exit("not NAME=REF: " + item)
            sha = sp.run(["git", "-C", a.repo, "rev-parse", "--verify", ref + "^{commit}"],
                         stdout=sp.PIPE, text=True, check=True).stdout.strip()
            sp.run(["git", "-C", a.repo, "archive", "-o", f"{d}/src/{name}.tar", sha], check=True)
            with open(f"{d}/src/{name}.sha", "w") as f:
                f.write(sha + "\n")
            t = time.monotonic()
            build(d, name, os.cpu_count())
            say(f"built {name} = {sha[:12]} in {time.monotonic() - t:.0f} s")
        shutil.rmtree(d + "/build", ignore_errors=True)
        with open(d + "/bundle.json", "w") as f:
            json.dump({"system": system(), "packed": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       "trees": {x.partition("=")[0]: read(f"{d}/src/{x.partition('=')[0]}.sha")
                                 for x in a.trees}}, f, indent=2)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with tarfile.open(a.out, "w:gz") as t:
            t.add(d, arcname=".")
    say(f"{a.out}: {os.path.getsize(a.out) / 1e6:.0f} MB, for {system()}")
    return 0


# ---- run: from your machine ---------------------------------------------------

def cmd_run(a):
    ssh = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", a.host]

    def far(script, **kw):
        kw.setdefault("stdout", sp.PIPE)
        return sp.run([*ssh, sudo + "sh -c " + shlex.quote(script)], **kw)

    sudo = ""
    r = far("id -u")
    if r.returncode:
        sys.exit("cannot reach " + a.host)
    if r.stdout.strip() != b"0":  # cloud images log in as a user of their own
        sudo = "sudo -n "
        if far("true").returncode:
            sys.exit(f"{a.host} is neither root nor a user with sudo without a password")
    r = far(f"cat {FAR}/bundle.sha 2>/dev/null; true")
    want = sha256(a.bundle)
    if r.stdout.decode().strip() != want:
        if r.stdout.strip():
            sys.exit(f"{FAR} on the machine is from another bundle; look at it first")
        say("copying the bundle")
        with open(a.bundle, "rb") as f:
            far(f"mkdir -p {FAR} && tar -xz -C {FAR}", stdin=f, check=True)
        args = shlex.join(["--disposable", "--plan", a.plan, "--hours", str(a.hours)])
        # setsid: the session must outlive this connection.
        far(f"cd {FAR} && echo {want} > bundle.sha && "
            f"(setsid nohup sh -c 'python3 kit/bench-away.py host {args}; echo $? > exit' "
            "> log 2>&1 < /dev/null &)", check=True)
    else:
        say("the session is there already; going on with it")

    seen = failed = 0
    while True:
        r = far(f"e=$(cat {FAR}/exit 2>/dev/null); tail -c +{seen + 1} {FAR}/log; printf '\\001%s' \"$e\"")
        text, mark, code = r.stdout.rpartition(b"\1")
        if r.returncode or not mark:
            failed += 1
            if failed > 30:
                say("no connection; the session goes on there. Run the same command again, and "
                    "remember that the machine still costs money.")
                return 1
        else:
            failed = 0
            seen += len(text)
            sys.stdout.write(text.decode(errors="replace"))
            sys.stdout.flush()
            if code.strip():
                break
        time.sleep(20 if a.plan == "full" else 3)

    costs = f"the machine {a.host} still costs money; delete it when you have what you need from it."
    there = far(f"test -s {FAR}/results.tar.gz").returncode
    if there not in (0, 1):  # ssh itself failed: nothing is known about the results
        say("no connection; do not delete anything, run the same command again")
        say(costs)
        return 1
    if there:
        say(f"no results: the session failed (exit {code.decode().strip()}), the log is above and in {FAR}/log there. "
            f"To start again, remove {FAR} on the machine and run this command again.")
        say(costs)
        return int(code) or 1
    os.makedirs(a.results, exist_ok=True)
    name = os.path.join(a.results, "away-%s.tar.gz" % time.strftime("%Y%m%dT%H%M%S"))
    with open(name, "wb") as f:
        copied = far(f"cat {FAR}/results.tar.gz", stdout=f).returncode == 0
    remote = far(f"sha256sum < {FAR}/results.tar.gz").stdout.decode().split()
    if not copied or remote[:1] != [sha256(name)]:
        os.unlink(name)
        say("the copy of the results failed or is damaged; they are still on the machine, do not delete it "
            "yet. Run the same command again.")
        return 1
    say(f"results: {name}, checked")
    say(f"NOW DELETE THE MACHINE {a.host} with its disks and its IP address. It costs money until then.")
    return int(code)


# ---- host: on the rented machine ----------------------------------------------

def cores_and_l3(base="/sys/devices/system/cpu"):
    """(physical cores, the most cores that share one L3 cache or 0 when the kernel does not say)"""
    cores, caches = set(), {}
    for d in os.listdir(base):
        if re.fullmatch(r"cpu\d+", d):
            core = read(f"{base}/{d}/topology/thread_siblings_list")
            cache = read(f"{base}/{d}/cache/index3/shared_cpu_list")
            if core:
                cores.add(core)
                if cache:
                    caches.setdefault(cache, set()).add(core)
    return len(cores), max(map(len, caches.values()), default=0)


def prepare(root):
    """Packages, sysctls, a fixed frequency. Returns what the machine is."""
    env = {**os.environ, "DEBIAN_FRONTEND": "noninteractive"}
    for cmd in (["apt-get", "-qq", "update"],
                ["apt-get", "-qq", "install", "-y", "--no-install-recommends", *PACKAGES.split()]):
        if sp.run(cmd, env=env, stdout=sp.DEVNULL).returncode:
            sys.exit("failed: " + " ".join(cmd))
    # perf comes with the kernel; without it only the profile is lost.
    sp.run(["apt-get", "-qq", "install", "-y", "--no-install-recommends", "linux-tools-generic",
            "linux-tools-" + platform.release()], env=env, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
    for name, value in (("kernel/perf_event_paranoid", "-1"), ("kernel/kptr_restrict", "0"),
                        ("net/ipv4/ip_local_port_range", "1024 65535"), ("net/core/somaxconn", "65535"),
                        ("kernel/numa_balancing", "0")):
        write("/proc/sys/" + name, value)
    cpu = "/sys/devices/system/cpu"
    for d in os.listdir(cpu):
        write(f"{cpu}/{d}/cpufreq/scaling_governor", "performance")
    boost_off = write(cpu + "/cpufreq/boost", "0") or write(cpu + "/intel_pstate/no_turbo", "1")
    nodes = [d for d in os.listdir("/sys/devices/system/node") if re.fullmatch(r"node\d+", d)] \
        if os.path.isdir("/sys/devices/system/node") else []
    events = "/sys/bus/event_source/devices"
    cores, l3 = cores_and_l3()
    return {"system": system(), "kernel": platform.release(), "cores": cores, "l3_cores": l3,
            "threads": os.cpu_count(), "numa_nodes": len(nodes), "boost_off": boost_off,
            "governor": read(cpu + "/cpu0/cpufreq/scaling_governor"),
            "counters": sorted(d for d in os.listdir(events) if re.match(r"cpu|armv|ibs|arm_spe", d))
            if os.path.isdir(events) else [],
            "perf": sp.run(["perf", "--version"], stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode == 0
            if shutil.which("perf") else False,
            "lscpu": sp.run(["lscpu"], stdout=sp.PIPE, text=True).stdout,
            "cpus": sp.run(["lscpu", "-e"], stdout=sp.PIPE, text=True).stdout}


def thread_points(top, l3):
    """Router threads to measure, up to top; l3 = cores that share one L3 cache, 0 if unknown.

    Doubling would cut through the caches of a machine with, say, three cores
    in each, so there the steps are whole caches: 1 3 6 12.
    """
    steps = (1, 2, 4, 8, 16, 24, 32, 48, 64, 96)
    if 2 < l3 < top and l3 & (l3 - 1):
        steps = [1] + [l3 << i for i in range(8)]
    return [n for n in steps if n < top] + [top]


def stages(plan, cores, trees, can_profile, l3=0, nodes=1):
    """[(name, script, minutes, settings)], the most valuable first."""
    load = cores // 2
    top = cores - load
    ns = thread_points(top, l3)
    full = plan == "full"
    common = {"LOAD_CORES": load, "LOADGENS": max(1, load // 8, nodes // 2), "CONNS": 1024 if cores > 8 else 128,
              "APP_PROCS": "auto", "RUNS": 5 if full else 1, "DUR": 10 if full else 2,
              "WARM": 2 if full else 1}
    out = []

    def sweep(name, workloads, variants, pairs, points=ns):
        s = {**common, "WORKLOADS": workloads, "VARIANTS": variants, "PAIRS": pairs,
             "NS": " ".join(map(str, points))}
        runs = len(workloads.split()) * len(variants.split()) * len(points) * s["RUNS"]
        out.append((name, "sweep.sh", runs * (s["DUR"] + s["WARM"] + 2.5) / 60, s))

    ab = ("base base2 head", "base2:base,head:base")
    for w in ("static", "conn", "capp", "tls", "tlsnew"):
        sweep(w, w, *ab)
    if "h2" in trees:
        sweep("h2", "h2", "h2", "")
        if "h2base" in trees:
            sweep("h2-tls", "tls", "h2base h2", "h2:h2base")
    few = sorted({1, max(n for n in ns if n <= 8), top})
    s = {**common, "LOCKS": 1, "WORKLOADS": "static capp", "VARIANTS": "base head", "SHIM": "shim",
         "NS": " ".join(map(str, few)), "LRUNS": 2 if full else 1, "LDUR": 10 if full else 2}
    out.append(("locks", "sweep.sh", 4 * len(few) * s["LRUNS"] * (s["LDUR"] + 11) / 60, s))
    if can_profile:
        for n in few[1:]:
            out.append((f"profile-{n}", "profile.sh", 5, {
                **common, "N": n, "V": "head", "WORKLOADS": "static conn", "PROFILE": "record c2c",
                "PERF_SEC": 15 if full else 3, "LOAD_SEC": 50}))
    return out


def cmd_host(a):
    if not a.disposable:
        sys.exit("this changes the settings of the machine for good; --disposable says that you know")
    if os.getuid():
        sys.exit("run it as root")
    root = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    os.umask(0o022)
    if a.inside:
        return measure(a, root)
    os.chmod(root, 0o755)  # the applications of the server run as nobody
    start = time.time()
    with open(root + "/bundle.json") as f:
        bundle = json.load(f)
    say("preparing the machine")
    me = prepare(root)
    say("%(cores)d cores, %(threads)d threads, %(l3_cores)d cores per L3, %(numa_nodes)d NUMA nodes, boost off: %(boost_off)s, "
        "counters: %(counters)s" % me)
    if me["cores"] < 2:
        sys.exit("one core is not enough")
    with open(root + "/machine.json", "w") as f:
        json.dump({**me, "bundle": bundle, "started": start}, f, indent=2)
    slot = [sys.executable, root + "/kit/bench_slot.py"]
    if not os.path.exists(root + "/bench-root.json"):
        sp.run([*slot, "init", "--root", root, "--quota", "50G", "--floor", "2G"], check=True)
    r = sp.run([*slot, "run", "--root", root, "--owner", "bench-away", "--need", "2G", "--wait", "1",
                "--time", str(60 * a.hours), "--", sys.executable, root + "/kit/bench-away.py", "host",
                "--disposable", "--inside", "--plan", a.plan, "--hours",
                str(a.hours - (time.time() - start) / 3600), *(["--no-profile"] if a.no_profile else [])])
    # Also after a failure: half of a session is still worth its money.
    with tarfile.open(root + "/results.tmp", "w:gz") as t:
        for name in ("jobs", "machine.json"):
            if os.path.exists(f"{root}/{name}"):
                t.add(f"{root}/{name}", arcname=name)
    os.rename(root + "/results.tmp", root + "/results.tar.gz")
    say(f"the session took {(time.time() - start) / 60:.0f} minutes")
    return r.returncode


def measure(a, root):
    end = time.monotonic() + 3600 * a.hours
    out, work = os.environ["BENCH_OUT"], os.environ["BENCH_WORK"]
    with open(root + "/machine.json") as f:
        me = json.load(f)
    trees = sorted(me["bundle"]["trees"])
    if me["bundle"]["system"] != me["system"]:
        say(f"the binaries are for {me['bundle']['system']}: building here")
        for name in trees:
            build(root, name, os.cpu_count())
    for name in trees:
        exe = f"{root}/trees/{name}/build/sbin/unitd"
        if sp.run([exe, "--version"], stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode:
            sys.exit(f"{exe} does not run")
    # A second copy of the same program shows the noise.
    shutil.rmtree(root + "/trees/base2", ignore_errors=True)
    shutil.copytree(root + "/trees/base", root + "/trees/base2")
    shim = work + "/mutexshim.so"
    sp.run(["cc", "-O2", "-shared", "-fPIC", "-o", shim, f"{root}/{SCALING}/mutexshim.c",
            "-ldl", "-lpthread"], check=True)

    summary, bad = [], 0
    for name, script, minutes, settings in stages(a.plan, me["cores"], trees,
                                                  not a.no_profile and me["perf"] and bool(me["counters"]),
                                                  me["l3_cores"], me["numa_nodes"]):
        left = (end - time.monotonic()) / 60
        # Ten minutes for the results and for deleting the machine.
        if a.plan == "full" and left < minutes + 10:
            say(f"skipped {name}: it needs {minutes:.0f} minutes, {left:.0f} are left")
            summary.append((name, "skipped", 0))
            continue
        say(f"{name}: about {minutes:.0f} minutes")
        # The router runs as nobody, and the work directory belongs to root alone.
        env = {**os.environ, **{k: str(v) for k, v in settings.items()}, "OUT": f"{out}/{name}",
               "TREES": root + "/trees", "OHA": root + "/oha", "R": work + "/r", "WWW": "/tmp/fu-away-www"}
        if "SHIM" in settings:
            env["SHIM"] = shim
        t = time.monotonic()
        with open(f"{out}/{name}.log", "w") as log:
            code = sp.run(["sh", f"{root}/{SCALING}/{script}"], env=env, stdout=log,
                          stderr=sp.STDOUT).returncode
        bad += code != 0
        took = (time.monotonic() - t) / 60
        summary.append((name, "ok" if code == 0 else f"FAILED ({code})", took))
        say(f"{name}: {summary[-1][1]}, {took:.1f} minutes")
        for data in os.listdir(f"{out}/{name}") if os.path.isdir(f"{out}/{name}") else ():
            if data.endswith(".data"):  # the reports are made; the samples are large
                os.unlink(f"{out}/{name}/{data}")
        with open(out + "/stages.txt", "w") as f:
            f.writelines("%-12s %-12s %5.1f min\n" % s for s in summary)
    print(read(out + "/stages.txt"), flush=True)
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    p = sub.add_parser("pack")
    p.add_argument("--repo", required=True)
    p.add_argument("--oha", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("trees", nargs="+", metavar="NAME=REF")
    for verb in ("run", "host"):
        p = sub.add_parser(verb)
        p.add_argument("--plan", choices=("full", "quick"), default="full")
        p.add_argument("--hours", type=float, default=5)
        if verb == "run":
            p.add_argument("host")
            p.add_argument("bundle")
            p.add_argument("--results", default="run/perf-lab/away")
        else:
            p.add_argument("--disposable", action="store_true")
            p.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
            p.add_argument("--no-profile", action="store_true")
    a = ap.parse_args()
    return {"pack": cmd_pack, "run": cmd_run, "host": cmd_host}[a.verb](a)


if __name__ == "__main__":
    sys.exit(main())
