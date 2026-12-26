"""soak.py -- the long run of release-bench: base and candidate side by side, under
the same load, while the configuration reloads and the applications restart.

host.py calls run() in place of the series of cases. Every 10 s each server gets
a reload that changes one number; every 30 s one of its applications restarts.
The load is a fixed, low rate, so a difference between the two sides is the
server's and not the load generator's. judge.soak_verdict() gives the answer.
"""
import collections
import contextlib
import http.client
import json
import os
import subprocess as sp
import sys
import threading
import time

SIDES = ("a1", "b1")
SEGMENT = 60
# name: (port offset, uri, connections, requests per second, extra options)
LOADS = {
    "static": (0, "/s/1k.txt", 4, 500, []),
    "python": (0, "/", 4, 300, []),
    "post": (0, "/", 4, 100, ["-m", "POST", "-D", "body16k"]),
    "asgi": (0, "/asgi", 4, 200, []),
    "php": (0, "/index.php", 4, 200, []),
    "tls-new": (1, "/s/1k.txt", 4, 20, ["--insecure", "--disable-keepalive"]),
}
RESTART = ("py", "asgi", "php")


def shm_kb(pid):
    total = 0
    with contextlib.suppress(OSError):
        for line in open(f"/proc/{pid}/maps"):
            if "memfd" in line or "/dev/zero" in line:
                a, b = line.split()[0].split("-")
                total += int(b, 16) - int(a, 16)
    return total // 1024


def router(server):
    """Memory, descriptors, CPU and IO of the router, or None."""
    for pid, line in server.tree().items():
        if "router" not in line:
            continue
        with contextlib.suppress(OSError, KeyError, ValueError):
            status = dict(x.split(":", 1) for x in open(f"/proc/{pid}/status"))
            out = {"pid": pid, "rss_kb": int(status["VmRSS"].split()[0]),
                   "fds": len(os.listdir(f"/proc/{pid}/fd")), "shm_kb": shm_kb(pid)}
            with contextlib.suppress(OSError):  # needs ptrace rights
                io = dict(x.split(":", 1) for x in open(f"/proc/{pid}/io"))
                out["read_kb"] = int(io["read_bytes"]) // 1024
                out["write_kb"] = int(io["write_bytes"]) // 1024
            return out
    return None


class Side:
    def __init__(self, name, server):
        self.name, self.server = name, server
        self.ok = collections.Counter()
        self.bad = collections.Counter()
        self.samples = []
        self.control = collections.Counter()


def load(side, name, job, root, end):
    offset, uri, conns, rate, options = LOADS[name]
    scheme = "https" if offset == 1 else "http"
    options = [f"{root}/{o}" if o == "body16k" else o for o in options]
    while True:
        left = int(end - time.time())
        if left < 1:
            return
        cmd = ["taskset", "-c", job["load_cpu"], job["oha"], "--no-tui", "--output-format", "json",
               "-z", f"{min(SEGMENT, left)}s", "-c", str(conns), "-q", str(rate), *options,
               f"{scheme}://127.0.0.1:{side.server.port + offset}{uri}"]
        try:
            r = sp.run(cmd, stdout=sp.PIPE, stderr=sp.PIPE, timeout=SEGMENT + 90)
            o = json.loads(r.stdout)
        except (sp.SubprocessError, OSError, ValueError):
            side.bad[name + ": the load generator failed"] += 1
            time.sleep(1)
            continue
        for status, n in o["statusCodeDistribution"].items():
            (side.ok if status == "200" else side.bad)[f"{name}: {status}"] += n
        for error, n in o["errorDistribution"].items():
            if error != "aborted due to deadline":  # oha's own end of a segment
                side.bad[f"{name}: {error[:80]}"] += n


def websocket(side, job, here, end):
    while time.time() < end - 3:
        try:
            r = sp.run(["taskset", "-c", job["load_cpu"], sys.executable, here + "/ws.py",
                        str(side.server.port + 4), "small", "60"],
                       stdout=sp.PIPE, stderr=sp.PIPE, timeout=120)
            (side.ok if r.returncode == 0 else side.bad)["ws: session"] += 1
        except (sp.SubprocessError, OSError):
            side.bad["ws: session"] += 1
        time.sleep(0.5)


def run(bench, server_class, here, period=10):
    """Soak for job["soak"] seconds. Returns the result of this host."""
    job, seconds = bench.job, bench.job["soak"]
    names = [n for n in LOADS if job["php"] != "none" or n != "php"]
    apps = [a for a in RESTART if job["php"] != "none" or a != "php"]
    sides, threads, crashes = [], [], []
    try:
        for name in SIDES:
            sides.append(Side(name, server_class(name, bench)))
        start = time.time()
        end = start + seconds
        for side in sides:
            threads += [threading.Thread(target=load, args=(side, n, job, bench.root, end),
                                         daemon=True) for n in names]
            threads.append(threading.Thread(target=websocket, args=(side, job, here, end),
                                            daemon=True))
        for t in threads:
            t.start()
        tick = 0
        while time.time() < end - period:
            tick += 1
            time.sleep(max(0, start + period * tick - time.time()))
            for side in sides:
                sample = router(side.server)
                if sample:
                    side.samples.append({"t": round(time.time() - start), **sample})
                try:
                    side.server.configure(body=(16 << 20) + tick % 2)
                    side.control["reloads"] += 1
                    if tick % 3 == 0:
                        app = apps[(tick // 3) % len(apps)]
                        side.server.ctl("GET", f"/control/applications/{app}/restart")
                        side.control["restarts"] += 1
                except (OSError, RuntimeError, http.client.HTTPException):
                    side.control["errors"] += 1
        for t in threads:
            t.join(SEGMENT + 120)
    finally:
        for side in sides:
            crashes += side.server.stop()
    return {"seconds": seconds, "crashes": crashes, "left": bench.left,
            "sides": {s.name: {"ok": sum(s.ok.values()), "bad": dict(s.bad),
                               "control": dict(s.control), "samples": s.samples}
                      for s in sides}}
