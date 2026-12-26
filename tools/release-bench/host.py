#!/usr/bin/env python3
"""host.py JOB.json -- the part of tools/release-bench.py that runs on a host.

It holds the bench lock of the host, fetches and builds two revisions with the
same flags, measures them, and writes result.json beside JOB.json. With an
image in the job, the build and the run happen inside that container.

  a1, a2  two copies of the last release; their difference is the noise
  b1      the candidate

With "soak": seconds in the job, a1 and b1 run one long load instead (soak.py).

All three run at the same time on their own ports, and take turns on every case,
so a slow drift of the host hits them alike. The server is pinned to one core
and the load generator to another.

Exit: 0 measured, 1 error, 75 the host was busy. Only this run's processes are
stopped, and only this run's lock is removed.
"""
import contextlib
import http.client
import json
import os
import platform
import re
import shutil
import signal
import socket
import subprocess as sp
import sys
import threading
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge  # noqa: E402
import soak  # noqa: E402

LOCK = "/tmp/fu-bench.lock"  # shared with every other benchmark on the host
BUSY = 75
SIDES = ("a1", "b1", "a2")
PORT = 18400
FATAL = re.compile(r"exited on signal (4|6|7|8|11)\b|\[emerg\]")
METRICS_PERF = "instructions:u,instructions:k"

# name: (port offset, uri, requests, options). 0 main, 1 TLS, 2 proxy,
# 3 an application with a dynamic number of processes.
HTTP = {
    "static-ka": (0, "/s/1k.txt", 12000, ""),
    "static-new": (0, "/s/1k.txt", 4000, "new"),
    "static-1m": (0, "/s/1m.txt", 1500, ""),
    "py-ka": (0, "/", 7000, ""),
    "py-new": (0, "/", 3000, "new"),
    "php-ka": (0, "/index.php", 7000, ""),
    "php-new": (0, "/index.php", 3000, "new"),
    "asgi-ka": (0, "/asgi", 4000, ""),
    "post-16k": (0, "/", 3000, "body16k"),
    "post-1m": (0, "/", 300, "body1m"),
    "py-1m": (0, "/big", 500, ""),
    "asgi-1m": (0, "/abig", 400, ""),
    "tls-ka": (1, "/s/1k.txt", 7000, ""),
    "tls-new": (1, "/s/1k.txt", 400, "new"),
    "proxy-ka": (2, "/s/1k.txt", 4000, ""),
    "proxy-py": (2, "/", 3000, ""),
    "pydyn-ka": (3, "/", 6000, ""),
}
# name: (kind of ws.py, rounds, messages per round)
WS = {"ws-small": ("small", 150, 32), "ws-frag": ("frag", 120, 32), "ws-60k": ("big", 300, 2)}
CASES = [*HTTP, *WS]


def say(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


def stop_on_signal(signum, _frame):
    raise SystemExit(128 + signum)


# ---- the host: lock, quiet, source ----------------------------------------

@contextlib.contextmanager
def lock(owner, wait):
    """Hold LOCK. Never touches a lock that another run made."""
    end = time.monotonic() + wait
    said = False
    while True:
        try:
            os.mkdir(LOCK)
            break
        except FileExistsError:
            if not said:
                with contextlib.suppress(OSError):
                    say("waiting for the lock of: " + open(LOCK + "/owner").read().strip())
                said = True
            if time.monotonic() > end:
                say("the host is busy")
                raise SystemExit(BUSY) from None
            time.sleep(5)
    try:
        with open(LOCK + "/owner", "w") as f:
            f.write("%s %s\n" % (owner, time.strftime("%Y-%m-%d %H:%M:%S %Z")))
        yield
    finally:
        shutil.rmtree(LOCK, ignore_errors=True)


def busy_percent(seconds=5):
    def read():
        f = [int(x) for x in open("/proc/stat").readline().split()[1:9]]
        return sum(f), f[3] + f[4]
    t0, i0 = read()
    time.sleep(seconds)
    t1, i1 = read()
    return 100 * (1 - (i1 - i0) / max(1, t1 - t0))


def wait_quiet(limit, wait):
    end = time.monotonic() + wait
    while True:
        b = busy_percent()
        if b <= limit:
            say("host is %.0f%% busy, starting" % b)
            return
        if time.monotonic() > end:
            say("the host stays %.0f%% busy" % b)
            raise SystemExit(BUSY)


def fetch(job, root):
    """Unpack both revisions with clean trees. Returns the sides to build."""
    git = ["git", "--git-dir", root + "/repo.git"]
    if not os.path.isdir(root + "/repo.git"):
        sp.run(["git", "init", "-q", "--bare", root + "/repo.git"], check=True)
    todo = []
    for side, sha in (("a1", job["base"]), ("b1", job["candidate"])):
        stamp = json.dumps([sha, job["image"], job["php"]])
        if read(f"{root}/{side}.built") == stamp:
            say(f"{side}: {sha[:12]} is built already")
            continue
        for old in ("a1", "a2") if side == "a1" else ("b1",):
            shutil.rmtree(f"{root}/{old}", ignore_errors=True)
            with contextlib.suppress(FileNotFoundError):
                os.unlink(f"{root}/{old}.built")
        sp.run([*git, "fetch", "-q", "--depth", "1", job["repo"], sha], check=True)
        os.makedirs(f"{root}/{side}")
        tar = sp.Popen([*git, "archive", sha], stdout=sp.PIPE)
        sp.run(["tar", "x", "-C", f"{root}/{side}"], stdin=tar.stdout, check=True)
        if tar.wait():
            raise RuntimeError("git archive failed")
        todo.append((side, stamp))
    return todo


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except FileNotFoundError:
        return None


def build(root, job):
    """The same flags for both sides; a2 is a copy of a1."""
    make = f"make -j{os.cpu_count()}"
    script = ("./configure --openssl --zlib && "
              "./configure python --config=python3-config --module=python3 && ")
    if job["php"] == "none":
        script += f"{make} && {make} python3"
    else:
        script += f"./configure php --module=php {job['php']} && {make} && {make} python3 php"
    for side, stamp in job["todo"]:
        say("building " + side)
        with open(f"{root}/{side}.log", "w") as log:
            r = sp.run(["sh", "-c", script], cwd=f"{root}/{side}", stdout=log, stderr=log)
            if r.returncode:
                tail = open(log.name).read()[-1500:]
                raise RuntimeError(f"build of {side} failed:\n{tail}")
        if side == "a1":
            shutil.copytree(f"{root}/a1", f"{root}/a2", symlinks=True)
        with open(f"{root}/{side}.built", "w") as f:
            f.write(stamp)


# ---- three servers --------------------------------------------------------

class Control(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=30)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(30)
        self.sock.connect(self.path)


class Server:
    """One unitd with its own ports, state and log."""

    def __init__(self, side, bench):
        self.side, self.bench = side, bench
        self.port = PORT + 10 * SIDES.index(side)
        self.dir = f"{bench.root}/w/{side}"
        shutil.rmtree(self.dir, ignore_errors=True)
        os.makedirs(self.dir + "/state")
        os.makedirs(self.dir + "/tmp")
        os.chmod(self.dir + "/tmp", 0o1777)  # as root, the router runs as nobody
        b = f"{bench.root}/{side}/build"
        self.proc = sp.Popen(
            ["taskset", "-c", bench.job["server_cpu"], b + "/sbin/unitd", "--no-daemon",
             "--control", f"unix:{self.dir}/c", "--pid", self.dir + "/pid",
             "--log", self.dir + "/log", "--statedir", self.dir + "/state",
             "--tmpdir", self.dir + "/tmp", "--modulesdir", b + "/lib/unit/modules"],
            stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        try:
            for _ in range(200):
                with contextlib.suppress(OSError):
                    self.ctl("GET", "/config")
                    break
                time.sleep(0.05)
            self.ctl("PUT", "/certificates/bench", read(bench.root + "/pem"))
            self.configure()
        except BaseException:
            self.stop()
            raise

    def ctl(self, method, uri, body=None):
        c = Control(self.dir + "/c")
        try:
            c.request(method, uri, body)
            r = c.getresponse()
            text = r.read()
        finally:
            c.close()
        if r.status != 200:
            raise RuntimeError(f"{self.side} {method} {uri}: {r.status} {text!r}")

    def configure(self, body=16 << 20):
        def at(offset):
            return "127.0.0.1:%d" % (self.port + offset)

        def python(module, processes):
            return {"type": "python", "path": HERE + "/app", "module": module,
                    "processes": processes}

        www = self.bench.root + "/www"
        php = {"type": "php", "root": HERE + "/www", "index": "index.php", "processes": 1}
        if self.bench.job["php"] == "none":
            php = python("wsgi", 1)  # the php cases do not run then
        self.ctl("PUT", "/config", json.dumps({
            "settings": {"listen_threads": 1, "http": {"max_body_size": body}},
            "listeners": {
                at(0): {"pass": "routes/main"},
                at(1): {"pass": "routes/main", "tls": {"certificate": "bench"}},
                at(2): {"pass": "routes/proxy"},
                at(3): {"pass": "applications/dyn"},
                at(4): {"pass": "applications/asgi"}},
            "routes": {
                "main": [
                    {"match": {"uri": "/s/*"}, "action": {"share": www + "$uri"}},
                    {"match": {"uri": "*.php"}, "action": {"pass": "applications/php"}},
                    {"match": {"uri": ["/asgi", "/abig"]},
                     "action": {"pass": "applications/asgi"}},
                    {"action": {"pass": "applications/py"}}],
                "proxy": [{"action": {"proxy": "http://" + at(0)}}]},
            "applications": {
                "py": python("wsgi", 1),
                "dyn": python("wsgi", {"max": 3, "spare": 1, "idle_timeout": 1}),
                "asgi": python("asgi", 1),
                "php": php}}))

    def tree(self):
        """{pid: command line} of this unitd and all its descendants."""
        table = {}
        for d in filter(str.isdigit, os.listdir("/proc")):
            with contextlib.suppress(OSError):
                stat = open(f"/proc/{d}/stat").read()
                line = open(f"/proc/{d}/cmdline").read().replace("\0", " ")
                table[int(d)] = (int(stat.rsplit(")", 1)[1].split()[1]), line)
        mine, size = {self.proc.pid}, 0
        while size != len(mine):
            size = len(mine)
            mine |= {p for p, (parent, _) in table.items() if parent in mine}
        return {p: table[p][1] for p in mine if p in table}

    def router_fds(self):
        for p, line in self.tree().items():
            if "router" in line:
                with contextlib.suppress(OSError):
                    return len(os.listdir(f"/proc/{p}/fd"))
        return None

    def alive(self):
        """Every process of this build, also one that lost its parent."""
        out, build_dir = [], f"{self.bench.root}/{self.side}/build/"
        for d in filter(str.isdigit, os.listdir("/proc")):
            with contextlib.suppress(OSError):
                if os.readlink(f"/proc/{d}/exe").startswith(build_dir):
                    out.append(int(d))
        return out

    def stop(self):
        """Stop every process. Returns the fatal lines of the log."""
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
        with contextlib.suppress(sp.TimeoutExpired):
            self.proc.wait(20)
        for _ in range(20):
            left = self.alive()
            if not left:
                break
            time.sleep(0.1)
        for p in left:
            with contextlib.suppress(OSError):
                self.bench.left.append({"v": self.side, "line": read(f"/proc/{p}/cmdline")
                                        .replace("\0", " ").strip()})
                os.kill(p, signal.SIGKILL)
        self.proc.wait()
        return [{"v": self.side, "line": x.strip()}
                for x in (read(self.dir + "/log") or "").splitlines() if FATAL.search(x)]


# ---- the series -----------------------------------------------------------

class Bench:
    def __init__(self, job, root):
        self.job, self.root = job, root
        self.rows, self.errors, self.crashes, self.restart = [], [], [], []
        self.left = []  # processes that outlived their server
        self.metric = "instr" if self.can_count() else "cpu_us"
        self.files()

    def can_count(self):
        """Hardware instruction counters: far less noise than CPU time."""
        try:
            r = sp.run(["perf", "stat", "-x,", "-e", METRICS_PERF, "true"],
                       stderr=sp.PIPE, stdout=sp.DEVNULL, text=True)
        except FileNotFoundError:
            return False
        rows = [x.split(",") for x in r.stderr.splitlines() if "instructions" in x]
        return r.returncode == 0 and len(rows) == 2 and all(x[0].isdigit() for x in rows)

    def files(self):
        os.makedirs(self.root + "/www/s", exist_ok=True)
        for path, size in (("www/s/1k.txt", 1 << 10), ("www/s/1m.txt", 1 << 20),
                           ("body16k", 1 << 14), ("body1m", 1 << 20)):
            with open(f"{self.root}/{path}", "wb") as f:
                f.write(b"x" * size)
        key, cert = self.root + "/key", self.root + "/cert"
        sp.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "9",
                "-subj", "/CN=localhost", "-keyout", key, "-out", cert],
               check=True, stderr=sp.DEVNULL)
        with open(self.root + "/pem", "w") as f:
            f.write(read(cert) + read(key))

    def oha(self, *args):
        r = sp.run(["taskset", "-c", self.job["load_cpu"], self.job["oha"], "--no-tui",
                    "--output-format", "json", *args], check=True, stdout=sp.PIPE, timeout=300)
        return json.loads(r.stdout)

    def command(self, server, case, scale):
        """The load generator's command line and the number of requests."""
        if case in WS:
            kind, rounds, per = WS[case]
            rounds = max(2, int(rounds * scale))
            return [sys.executable, HERE + "/ws.py", str(server.port + 4), kind,
                    str(rounds)], rounds * per
        offset, uri, n, option = HTTP[case]
        n = max(8, int(n * scale))
        cmd = [self.job["oha"], "--no-tui", "--output-format", "json", "-n", str(n), "-c", "4"]
        if option == "new":
            cmd.append("--disable-keepalive")
        elif option:
            cmd += ["-m", "POST", "-D", f"{self.root}/{option}"]
        if offset == 1:
            cmd.append("--insecure")
        scheme = "https" if offset == 1 else "http"
        return [*cmd, f"{scheme}://127.0.0.1:{server.port + offset}{uri}"], n

    def load(self, server, case, scale=1.0, wrap=()):
        cmd, n = self.command(server, case, scale)
        t = time.monotonic()
        out = sp.run([*wrap, "taskset", "-c", self.job["load_cpu"], *cmd],
                     check=True, stdout=sp.PIPE, timeout=300).stdout
        wall = time.monotonic() - t
        if case in HTTP:
            o = json.loads(out)
            if o["statusCodeDistribution"] != {"200": n}:
                raise RuntimeError("answers %s, errors %s" % (
                    o["statusCodeDistribution"], o["errorDistribution"]))
            wall = n / o["summary"]["requestsPerSec"]
        return n, 1e6 * wall / n

    def measure(self, server, case):
        self.load(server, case, 0.05)  # warm up
        pids = [p for p, line in server.tree().items()
                if re.search("router|application|prototype", line)
                and (case == "pydyn-ka" or '"dyn"' not in line)]
        wrap, out = (), self.root + "/w/perf.txt"
        if self.metric == "instr":
            wrap = ("perf", "stat", "-x,", "-o", out, "-e", METRICS_PERF,
                    "-p", ",".join(map(str, pids)), "--")
        before = cpu_ns(pids)
        n, wall = self.load(server, case, 1.0, wrap)
        after = cpu_ns(pids)
        row = {"cpu_us": sum(v - before[t] for t, v in after.items() if t in before) / 1000 / n,
               "wall_us": wall}
        if wrap:
            count = 0
            for line in open(out):
                f = line.split(",")
                if len(f) > 4 and f[2].startswith("instructions"):
                    if float(f[4]) < 99:
                        raise RuntimeError("perf multiplexed the counter: " + line)
                    count += int(f[0])
            row["instr"] = count / n
        return row

    def series(self, number, rounds, cases):
        say(f"pass {number}: {len(cases)} cases, {rounds} rounds")
        for r in range(rounds):
            servers = {}
            try:
                for side in SIDES:
                    servers[side] = Server(side, self)
                for case in cases:
                    for k in range(3):
                        side = SIDES[(r + k) % 3]
                        self.one(servers[side], number, r, case)
            finally:
                for s in servers.values():
                    self.crashes += s.stop()

    def one(self, server, number, r, case):
        # perf refuses a process that ends while it attaches, so a failure
        # counts only when it repeats.
        for attempt in range(3):
            try:
                row = self.measure(server, case)
            except (sp.SubprocessError, RuntimeError, OSError) as e:
                error = str(e)
                time.sleep(1)
                continue
            self.rows.append({"pass": number, "round": r, "v": server.side, "case": case, **row})
            return
        self.errors.append({"pass": number, "round": r, "v": server.side, "case": case,
                            "error": error[-300:]})

    def restarts(self, side, seconds):
        """Restart the application and reload the configuration under load."""
        server, done, errors = Server(side, self), threading.Event(), []
        count = 0

        def poke():
            nonlocal count
            try:
                while not done.is_set():
                    server.ctl("GET", "/control/applications/py/restart")
                    done.wait(0.2)
                    server.configure()
                    count += 1
                    done.wait(0.2)
            except (OSError, RuntimeError, http.client.HTTPException) as e:
                errors.append("control: %s" % e)

        try:
            self.load(server, "py-ka", 0.1)
            fds = server.router_fds()
            t = threading.Thread(target=poke)
            t.start()
            try:
                o = self.oha("-z", f"{seconds}s", "-c", "8", f"http://127.0.0.1:{server.port}/")
            finally:
                done.set()
                t.join()
            time.sleep(1)
            for k, n in o["errorDistribution"].items():
                if k != "aborted due to deadline":  # oha's own end of the run
                    errors.append(f"{n} x {k}")
            for k, n in o["statusCodeDistribution"].items():
                if k != "200":
                    errors.append(f"{n} x status {k}")
            grown = (server.router_fds() or 0) - (fds or 0)
            if grown > 5:
                errors.append(f"the router holds {grown} more descriptors")
        except (sp.SubprocessError, RuntimeError, OSError) as e:
            errors.append(str(e)[-300:])
        finally:
            self.crashes += server.stop()
        self.restart.append({"v": side, "reloads": count, "errors": errors})

    def run(self):
        job = self.job
        cases = [c for c in job["cases"] if job["php"] != "none" or not c.startswith("php-")]
        for port in range(PORT, PORT + 30):
            with socket.socket() as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(("127.0.0.1", port))  # a leftover server must fail here
        self.series(1, job["rounds"], cases)
        again = [c for c, r in judge.judge_host(self.rows, self.metric).items()
                 if r["state"] != "clear"]
        if again:
            say("not clear yet: " + " ".join(again))
            self.series(2, 2 * job["rounds"], again)
        say("restarts and reloads under load")
        for side in ["a1"] * 2 + ["b1"] * job["restarts"]:
            self.restarts(side, 10)
        return {"metric": self.metric, "rows": self.rows, "errors": self.errors,
                "crashes": self.crashes, "restart": self.restart, "left": self.left}


def cpu_ns(pids):
    out = {}
    for p in pids:
        with contextlib.suppress(OSError):
            for t in os.listdir(f"/proc/{p}/task"):
                out[t] = int(open(f"/proc/{p}/task/{t}/schedstat").read().split()[0])
    return out


def in_container(job, path, root):
    """Run the inner part in the job's image, as this user."""
    name = "release-bench-%d" % os.getpid()
    cmd = [
        "docker", "run", "--rm", "--init", "--name", name,
        "--user", f"{os.getuid()}:{os.getgid()}", "--cap-add", "PERFMON",
        "--security-opt", "seccomp=unconfined", "-e", "HOME=/tmp",
        "-v", f"{root}:{root}", "-v", f"{job['oha']}:{job['oha']}:ro", "-w", root,
        "--entrypoint", "python3", job["image"], HERE + "/host.py", path, "--inner"]
    try:
        return sp.run(cmd).returncode
    except SystemExit:  # a signal ends the client, not the container
        sp.run(["docker", "rm", "-f", name], stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        raise


def inner(job, path, root):
    build(root, job)
    wait_quiet(job["busy"], 600)
    bench = Bench(job, root)
    result = soak.run(bench, Server, HERE) if job.get("soak") else bench.run()
    result["arch"] = platform.machine()
    result["libc"] = "glibc" if platform.libc_ver()[0] == "glibc" else "musl"
    with open(path + ".tmp", "w") as f:
        json.dump(result, f)
    os.replace(path + ".tmp", os.path.dirname(path) + "/result.json")
    return 0


def main():
    path = os.path.abspath(sys.argv[1])
    job = json.loads(read(path))
    root = job["dir"]
    for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(s, stop_on_signal)
    os.environ["LC_ALL"] = "C"
    if "--inner" in sys.argv:
        return inner(job, path, root)
    siblings = read(f"/sys/devices/system/cpu/cpu{job['server_cpu']}/topology/thread_siblings_list")
    if siblings and job["load_cpu"] in re.split("[,-]", siblings.strip()):
        say("the server core and the load core are one physical core: %s" % siblings.strip())
        return 1
    with lock(job["owner"], job["wait"]):
        job["todo"] = fetch(job, root)
        with open(path, "w") as f:
            json.dump(job, f)
        return in_container(job, path, root) if job["image"] else inner(job, path, root)


if __name__ == "__main__":
    status = 1
    try:
        status = main()
    except SystemExit as e:
        status = e.code
    except BaseException:
        traceback.print_exc()
    if "--inner" not in sys.argv:
        with open(os.path.dirname(os.path.abspath(sys.argv[1])) + "/exit", "w") as f:
            f.write("%s\n" % status)
    sys.exit(status)
