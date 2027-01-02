#!/usr/bin/env python3
"""bench_slot.py -- one job at a time on a shared host, inside a disk budget.

Usage:
  bench_slot.py [--role ROLE] init   --root DIR --quota 20G [--floor 10G]
  bench_slot.py [--role ROLE] status --root DIR
  bench_slot.py [--role ROLE] clean  --root DIR [--apply] [--wait MIN]
  bench_slot.py [--role ROLE] run    --root DIR --owner TEXT [--need 2G]
                                  [--limit 8G] [--time MIN] [--wait MIN] -- COMMAND...
  bench_slot.py [--role ROLE] scratch --root DIR [--cache DIR] [--save GLOB]...
                                  [--keep-work] [--lock] -- COMMAND...

run takes the lock of the host, makes room, runs COMMAND in an empty directory,
stops every process that is left, deletes the work directory and frees the
lock. It does the last three also when COMMAND fails, runs out of time or
uses too much disk. COMMAND finds two directories in its environment:
  BENCH_WORK   builds and temporary files; deleted at the end (also the cwd).
               It is DIR/work for every job: a compiler cache such as sccache
               finds a Rust crate again only under the same path.
  BENCH_OUT    results; kept, see below
A container that COMMAND starts needs --label fu-bench-job=$BENCH_JOB, or it
outlives the job.

scratch is for a test, sanitizer or debug run that measures nothing. It needs
no init and sets no limit, and runs go in parallel. At the end it deletes only
the work that it made:
  BENCH_WORK   DIR/slots/<n>/work, TMPDIR is BENCH_WORK/tmp. A run takes the
               first free n, so the path repeats and sccache can hit.
  BENCH_OUT    DIR/jobs/<job>/out, kept
Before the delete it copies into out what cannot be built again: *.log files and
--save matches (under logs/), and from each git checkout the commits that no
remote has, the uncommitted changes and the small new files (under git/). When
a copy fails, work stays, and its slot is not used again until it is moved away.
It stops the processes of the job and removes its containers and images, which
need --label fu-bench-job=$BENCH_JOB.

The caches of Go, Cargo, sccache and ccache are shared by all runs, in --cache
(DIR/cache), and are never deleted with a job. A variable that is already set
wins. CARGO_TARGET_DIR is unset, so that build output stays in work. sccache is
used when it is in PATH or in DIR/bin. --lock takes the lock of the host: use it
on a bench host, where a run beside a measurement spoils it.

What run and clean may delete. Only DIR/bench-root.json decides, and a directory without
that file is refused. init writes it. Its rules name patterns under DIR:
  cache    can be built again. The oldest go first, when room is needed.
  result   goes only when it is collected and older than the days of the rule.
           Collected means that a file named "collected" is in it: whoever has
           copied the result away creates that file.
All other files are reported and never touched, and so is anything that holds a
git checkout. Nothing with a mount point below it is deleted.
clean only lists what would go; --apply deletes it.

The tool also owns two names in DIR: work, for the job, and .bench-slot-trash.
init refuses a directory that already has one of them. While a job runs, the
file .work-job names the directory that the tool made; any other work is never
deleted.

  --quota   what the whole of DIR may take
  --floor   free space that must stay on the file system
  --need    room to make before the job starts
  --limit   a job that takes more than this is stopped (default: --need x 4)

--role runs the same on the host of that role (tools/hosts). A dropped
connection does not end a job there.

The lock is the directory /tmp/fu-bench.lock (BENCH_LOCK), the same one that
release-bench and the perf lab take. A lock is taken over only when it names
its process and that process is gone. Any other lock is waited for. On a host
shared with others, "claims": DIR in bench-root.json names the directory of the
older CLAIMED-* files: a foreign claim there counts as a lock, and a job
writes its own.

Exit: that of COMMAND, 75 the host is busy, 74 not enough room, 76 stopped for
its time or disk limit, 2 a usage error.
"""
import argparse
import contextlib
import ctypes
import fcntl
import fnmatch
import json
import os
import re
import shlex
import shutil
import signal
import stat as stat_module
import subprocess as sp
import sys
import threading
import time

LOCK = os.environ.get("BENCH_LOCK") or "/tmp/fu-bench.lock"
CONFIG = "bench-root.json"
TRASH = ".bench-slot-trash"
MARK = ".work-job"  # beside work while a job has it: the identity of that directory
NO_ROOM, BUSY, STOPPED = 74, 75, 76
RULES = [
    {"path": "jobs/*", "kind": "result", "days": 14},
]


def say(text):
    print("bench-slot: " + text, file=sys.stderr, flush=True)


class Refused(Exception):
    """Something the caller must fix. The text says what."""


class NoRoom(Exception):
    pass


def size(text):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([KMGT]?)", text.upper())
    if not m:
        raise argparse.ArgumentTypeError("not a size: " + text)
    return int(float(m.group(1)) * 1024 ** " KMGT".index(m.group(2) or " "))


def human(n):
    for unit in "BKMG":
        if abs(n) < 1024:
            break
        n /= 1024
    else:
        unit = "T"
    return f"{n:.0f}{unit}" if unit in "BK" else f"{n:.1f}{unit}"


def read(path):
    with contextlib.suppress(OSError):
        with open(path) as f:
            return f.read()
    return ""


def mounted(path):
    """A mount point at or below path, or "". A delete would go into it."""
    for line in read("/proc/self/mountinfo").splitlines():
        at = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), line.split()[4])
        if at == path or at.startswith(path + "/"):
            return at
    return ""


def has_checkout(path):
    """True when path or a directory below it is, or may be, a git checkout. Links are not followed."""
    if os.path.islink(path) or not os.path.isdir(path):
        return False
    unread = []
    return any(".git" in dirs or ".git" in files
               for _, dirs, files in os.walk(path, onerror=unread.append)) or bool(unread)


def identity(path):
    with contextlib.suppress(OSError):
        s = os.lstat(path)
        return f"{s.st_dev}:{s.st_ino}"
    return ""


def quit_once(signum, _frame):
    """Exit on a signal. A second one must not cut the clean-up and free the lock."""
    for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(s, signal.SIG_IGN)
    raise SystemExit(128 + signum)


def alive(pid):
    return pid.isdigit() and os.path.exists("/proc/" + pid)


# ---- processes ----------------------------------------------------------------

def stat(pid):
    """(parent, start time), or None when there is no such process."""
    f = read(f"/proc/{pid}/stat").rpartition(")")[2].split()
    return (int(f[1]), f[19]) if f and f[0] not in "ZX" else None


def descendants(top):
    parent = {int(p): s[0] for p in os.listdir("/proc") if p.isdigit() and (s := stat(p))}
    found = {top}
    while True:
        more = {p for p, up in parent.items() if up in found} - found
        if not more:
            return found - {top}
        found |= more


def ancestors():
    found, p = set(), os.getpid()
    while p > 1 and p not in found and (s := stat(p)):
        found.add(p)
        p = s[0]
    return found


def users_of(directory):
    """Processes that run a program from directory or stand in it, never one of our callers.

    The environment is no proof: unitd writes its title over it.
    """
    found = set()
    for p in filter(str.isdigit, os.listdir("/proc")):
        for link in ("exe", "cwd"):
            with contextlib.suppress(OSError):
                if (os.readlink(f"/proc/{p}/{link}") + "/").startswith(directory + "/"):
                    found.add(int(p))
    return found - ancestors()


def stop(find):
    """Stop all that find() returns: TERM, five seconds, KILL. Returns how many."""
    seen = set()
    for wait, sig in ((5, signal.SIGTERM), (5, signal.SIGKILL)):
        end = time.monotonic() + wait
        sent = set()
        while (left := find()) and time.monotonic() < end:
            for p in left - sent:
                with contextlib.suppress(OSError):
                    os.kill(p, sig)
            sent |= left
            seen |= left
            with contextlib.suppress(ChildProcessError):
                while os.waitpid(-1, os.WNOHANG)[0]:
                    pass
            time.sleep(0.05)
    if left:
        say("could not stop: " + " ".join(map(str, sorted(left))))
    return len(seen)


def remove_containers(job):
    if not shutil.which("docker"):
        return
    with contextlib.suppress(sp.SubprocessError):
        ids = sp.run(["docker", "ps", "-aq", "--filter", "label=fu-bench-job=" + job],
                     stdout=sp.PIPE, stderr=sp.DEVNULL, text=True, timeout=60).stdout.split()
        if ids:
            say(f"removing {len(ids)} containers of the job")
            sp.run(["docker", "rm", "-f", *ids], stdout=sp.DEVNULL, timeout=120)


def remove_images(job):
    """Images that were built with the label of the job. No -f: an image in use stays."""
    if not shutil.which("docker"):
        return
    with contextlib.suppress(sp.SubprocessError):
        names = sp.run(["docker", "images", "--filter", "label=fu-bench-job=" + job,
                        "--format", "{{.Repository}}:{{.Tag}} {{.ID}}"],
                       stdout=sp.PIPE, stderr=sp.DEVNULL, text=True, timeout=60).stdout.split("\n")
        ids = [i if "<none>" in n else n for n, _, i in (x.partition(" ") for x in names if x)]
        if ids:
            say(f"removing {len(ids)} images of the job")
            sp.run(["docker", "rmi", *ids], stdout=sp.DEVNULL, timeout=300)


# ---- caches -------------------------------------------------------------------

CACHE_LIMIT = "5G"  # for each of sccache, ccache and the Go build cache


def cache_env(root, cache, slot):
    env = dict(os.environ)
    env.pop("CARGO_TARGET_DIR", None)
    for name, value in (("GOCACHE", f"{cache}/go-build"), ("GOMODCACHE", f"{cache}/go-mod"),
                        ("CARGO_HOME", f"{cache}/cargo"), ("CCACHE_DIR", f"{cache}/ccache"),
                        ("CCACHE_MAXSIZE", CACHE_LIMIT), ("SCCACHE_DIR", f"{cache}/sccache"),
                        ("SCCACHE_CACHE_SIZE", CACHE_LIMIT)):
        env.setdefault(name, value)
    sccache = shutil.which("sccache") or shutil.which("sccache", path=root + "/bin")
    if sccache:
        env.setdefault("RUSTC_WRAPPER", sccache)
        env.setdefault("CARGO_INCREMENTAL", "0")  # sccache does not cache an incremental build
        # A server of our own: stopping the processes of this job must not end another's build.
        env["SCCACHE_SERVER_PORT"] = str(4300 + slot)
    return env


def trim(directory, limit):
    """Delete the oldest files until directory fits. Go has an age limit only, and marks what it uses."""
    files, total = [], 0
    for top, _, names in os.walk(directory):
        for n in names:
            with contextlib.suppress(OSError):
                s = os.lstat(f"{top}/{n}")
                total += s.st_blocks * 512
                files.append((s.st_mtime, s.st_blocks * 512, f"{top}/{n}"))
    for changed, n, path in sorted(files):
        if total <= limit or time.time() - changed < 86400:
            break
        with contextlib.suppress(OSError):
            os.unlink(path)
            total -= n


def take_slot(root):
    """(number, open lock file) of the first slot with no run and no work left in it."""
    for n in range(1, 100):
        place = f"{root}/slots/{n}"
        os.makedirs(place, exist_ok=True)
        f = open(place + "/lock", "a")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            continue
        if not os.path.lexists(place + "/work"):
            return n, f
        say(f"{place}/work is left from a run that was killed or kept it; not touched")
        f.close()
    raise Refused(f"no free slot in {root}/slots")


# ---- what a scratch run keeps -------------------------------------------------

SMALL, LOGS = 8 << 20, 200 << 20


def save_files(work, out, globs):
    """Copy logs and --save matches. A log above SMALL keeps its end only."""
    total = 0
    for top, dirs, files in os.walk(work):
        dirs.sort()
        for name in sorted(files):
            path = f"{top}/{name}"
            rel = os.path.relpath(path, work)
            asked = any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(name, g) for g in globs)
            if not (asked or name.endswith(".log")) or not os.path.isfile(path) or os.path.islink(path):
                continue
            n = os.path.getsize(path)
            if not asked:
                if total + min(n, SMALL) > LOGS:
                    say(f"not saved, over {human(LOGS)} of logs: {rel}")
                    continue
                total += min(n, SMALL)
            to = f"{out}/logs/{rel}"
            os.makedirs(os.path.dirname(to), exist_ok=True)
            with open(path, "rb") as f, open(to, "wb") as t:
                if not asked and n > SMALL:
                    f.seek(n - SMALL)
                shutil.copyfileobj(f, t)


def save_checkouts(work, out):
    """Write to out what only a git checkout below work has. Raises when that fails."""
    unread = []
    tops = [top for top, dirs, files in os.walk(work, onerror=unread.append)
            if ".git" in dirs or ".git" in files]
    if unread:
        raise unread[0]
    for number, top in enumerate(tops):
        def git(*args):
            return sp.run(["git", "-c", "safe.directory=*", "-C", top, *args],
                          stdout=sp.PIPE, check=True, timeout=300).stdout

        refs = ["HEAD"]
        if os.path.isdir(top + "/.git"):  # a worktree leaves its branches in the outer repository
            refs += ["--branches", "--tags"]
            if git("for-each-ref", "refs/stash"):
                refs.append("refs/stash")
        fetched = git("rev-parse", "--git-path", "FETCH_HEAD").decode().strip()
        skip = ["--remotes"]
        if read(os.path.join(top, fetched)):
            skip.append("FETCH_HEAD")  # downloaded, not made here
        commits = git("rev-list", "-n", "1", *refs, "--not", *skip)
        changes = git("diff", "--binary", "HEAD")
        new = [f for f in git("ls-files", "-z", "--others", "--exclude-standard").decode().split("\0")
               if f and os.path.isfile(f"{top}/{f}") and not os.path.islink(f"{top}/{f}")
               and os.path.getsize(f"{top}/{f}") <= SMALL // 8]
        if not (commits or changes or new):
            continue
        to = f"{out}/git/{number}"
        os.makedirs(to, exist_ok=True)
        with open(to + "/from", "w") as f:
            f.write(os.path.relpath(top, work) + "\n" + git("rev-parse", "HEAD").decode())
        if commits:
            git("bundle", "create", to + "/commits.bundle", *refs, "--not", *skip)
        if changes:
            with open(to + "/changes.patch", "wb") as f:
                f.write(changes)
        for name in new:
            os.makedirs(os.path.dirname(f"{to}/new/{name}"), exist_ok=True)
            shutil.copyfile(f"{top}/{name}", f"{to}/new/{name}")


# ---- the lock -----------------------------------------------------------------

def holder():
    return dict(x.split("=", 1) for x in read(LOCK + "/holder").splitlines() if "=" in x)


def abandoned(h):
    """True only when the lock names a process and that process is gone."""
    if not h.get("pid", "").isdigit() or not h.get("start") or not h.get("boot"):
        return False
    if h["boot"] != read("/proc/sys/kernel/random/boot_id").strip():
        return True
    s = stat(h["pid"])
    return s is None or s[1] != h["start"]


@contextlib.contextmanager
def guard():
    """Two waiters must not take over the same lock one after the other."""
    path = LOCK + ".guard"
    try:
        fd = os.open(path, os.O_RDONLY)  # flock needs no write access, and another user made it
    except FileNotFoundError:
        try:
            fd = os.open(path, os.O_RDONLY | os.O_CREAT, 0o666)
            with contextlib.suppress(OSError):
                os.chmod(path, 0o666)
        except PermissionError:  # another user made it in between
            fd = os.open(path, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def foreign_claim(claims):
    """A CLAIMED-* file of somebody else. An empty one counts for 72 hours."""
    for name in sorted(os.listdir(claims)) if claims else ():
        path = f"{claims}/{name}"
        with contextlib.suppress(FileNotFoundError):
            s = os.stat(path)
            if not name.startswith("CLAIMED-"):
                continue
            if not s.st_size:
                if time.time() - s.st_mtime < 72 * 3600:
                    return name
                continue
            c = dict(x.split("=", 1) for x in read(path).splitlines() if "=" in x)
            if c.get("boot") and abandoned(c):
                continue  # ours, of a job that is gone
            expires = c.get("expires", "")
            if (c.get("format") == "perflab-1" and expires.isdigit()
                    and time.time() > int(expires) + 600 and not alive(c.get("pid", ""))):
                continue  # stale, as tools/perf-lab/remote.sh reads it
            return name
    return None


def own_lock():
    """The lock is a directory of our user. Only then its holder file can be trusted."""
    with contextlib.suppress(OSError):
        s = os.lstat(LOCK)
        return stat_module.S_ISDIR(s.st_mode) and s.st_uid == os.getuid()
    return False


def try_lock(owner, job_dir, claims, job):
    with guard():
        h = holder()
        if own_lock() and abandoned(h):
            try:
                os.rename(LOCK, f"{LOCK}.old-{os.getpid()}")
            except OSError:
                return False  # a lock of another user: only that user can free it
            shutil.rmtree(f"{LOCK}.old-{os.getpid()}", ignore_errors=True)
            say("took over the lock of a dead process: " + h.get("owner", "?"))
            if h.get("claim"):
                with contextlib.suppress(OSError):
                    os.unlink(h["claim"])
            if h.get("job"):
                remove_containers(h["job"])
            if h.get("container") and shutil.which("docker"):
                try:
                    sp.run(["docker", "rm", "-f", h["container"]], stdout=sp.DEVNULL, stderr=sp.DEVNULL, timeout=120)
                except sp.TimeoutExpired:
                    say("docker did not remove the container " + h["container"] + "; look at it")
            dirs = [d for d in h.get("dir", "").split(":") if os.path.isabs(d)]
            if dirs:
                n = stop(lambda: set().union(*map(users_of, dirs)))
                if n:
                    say(f"stopped {n} processes that it left")
        if foreign_claim(claims):
            return False
        try:
            os.mkdir(LOCK)
        except FileExistsError:
            return False
        try:
            claim = f"{claims}/CLAIMED-bench-slot-{os.getpid()}" if claims else ""
            me = {"pid": os.getpid(), "start": stat(os.getpid())[1], "owner": owner, "dir": job_dir,
                  "job": job, "claim": claim,
                  "boot": read("/proc/sys/kernel/random/boot_id").strip()}
            with open(LOCK + "/holder", "w") as f:
                f.write("".join(f"{k}={' '.join(str(v).split())}\n" for k, v in me.items()))
            with open(LOCK + "/owner", "w") as f:
                f.write("%s %s\n" % (owner, time.strftime("%Y-%m-%d %H:%M:%S %Z")))
            if claim:
                now = int(time.time())
                with open(claim, "w") as f:
                    f.write(f"format=perflab-1\nwho={owner}\npid={os.getpid()}\nstarted={now}\n"
                            f"expires={now}\nstart={me['start']}\nboot={me['boot']}\n")
        except BaseException:
            shutil.rmtree(LOCK, ignore_errors=True)  # a lock with no holder stays for ever
            raise
    return True


@contextlib.contextmanager
def lock(owner, minutes, job_dir="", claims="", job=""):
    end = time.monotonic() + 60 * minutes
    said = False
    while not try_lock(owner, job_dir, claims, job):
        if not said:
            say("waiting for the lock of: " + (read(LOCK + "/owner").strip()
                                               or foreign_claim(claims) or "nobody named"))
            said = True
        if time.monotonic() >= end:
            say("the host is busy")
            raise SystemExit(BUSY)
        time.sleep(min(5, max(0.05, end - time.monotonic())))
    try:
        yield
    finally:
        if claims:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(f"{claims}/CLAIMED-bench-slot-{os.getpid()}")
        shutil.rmtree(LOCK, ignore_errors=True)


# ---- the disk -----------------------------------------------------------------

def disk_use(path):
    """Bytes on disk. A file with two names counts once; links are not followed."""
    total, seen, todo = 0, set(), [path]
    while todo:
        p = todo.pop()
        with contextlib.suppress(OSError):
            s = os.lstat(p)
            if s.st_nlink > 1 and not os.path.isdir(p):
                if (s.st_dev, s.st_ino) in seen:
                    continue
                seen.add((s.st_dev, s.st_ino))
            total += s.st_blocks * 512
            if os.path.isdir(p) and not os.path.islink(p):
                todo += [e.path for e in os.scandir(p)]
    return total


def free(path):
    s = os.statvfs(path)
    return s.f_bavail * s.f_frsize


def remove_tree(top):
    """Delete top. Nothing when a mount point is below it."""
    def writable(function, path, _):  # Go makes its module cache read-only
        with contextlib.suppress(OSError):
            for p in (os.path.dirname(path), path):
                # the parent of top is not ours to change. Directories only: a link
                # points elsewhere, and a file can have a second name outside.
                if p.startswith(top) and stat_module.S_ISDIR(os.lstat(p).st_mode):
                    os.chmod(p, 0o700)
            if function in (os.unlink, os.rmdir):
                function(path)  # others need more arguments; the next pass does them
    if at := mounted(top):
        say(f"not deleted {top}: {at} is a mount point")
        return
    for _ in range(8):  # one pass per level of directories that cannot be listed
        if not os.path.exists(top):
            return
        shutil.rmtree(top, onerror=writable)
    if os.path.exists(top):
        say(f"cannot delete all of {top}: files of another user?")


class Root:
    """A directory that this tool may clean."""

    def __init__(self, path):
        self.dir = os.path.realpath(path)
        text = read(f"{self.dir}/{CONFIG}")
        if not text:
            raise Refused(f"{self.dir} has no {CONFIG}; bench_slot.py init writes it")
        if os.stat(f"{self.dir}/{CONFIG}").st_uid != os.getuid():
            raise Refused(f"{self.dir}/{CONFIG} belongs to another user")
        try:
            c = json.loads(text)
            self.quota, self.floor = size(str(c["quota"])), size(str(c["floor"]))
            self.claims = c.get("claims", "")
            self.rules = [(r["path"], r["kind"], r.get("days")) for r in c["rules"]]
        except (ValueError, KeyError, TypeError, argparse.ArgumentTypeError) as e:
            raise Refused(f"{self.dir}/{CONFIG}: {e!r}") from None
        if self.claims and not os.path.isdir(self.claims):
            raise Refused(f"{CONFIG}: no directory for claims: {self.claims}")
        for path, kind, days in self.rules:
            parts = path.split("/")
            if kind not in ("cache", "result") or (kind == "result") != isinstance(days, int):
                raise Refused(f"{CONFIG}: a rule is a cache, or a result with days: {path}")
            if "" in parts or {".", "..", "**"} & set(parts) or parts[0] == "*":
                raise Refused(f"{CONFIG}: a rule names a directory below the root: {path}")

    def match(self, pattern):
        """Paths under the root, never through a symbolic link."""
        found = [self.dir]
        for part in pattern.split("/"):
            found = [f"{d}/{n}" for d in found if os.path.isdir(d) and not os.path.islink(d)
                     for n in sorted(os.listdir(d)) if fnmatch.fnmatchcase(n, part)]
        return found

    def entries(self):
        """(path, kind, bytes, last change, why it must stay or "")."""
        out, now = [], time.time()
        for pattern, kind, days in self.rules:
            for p in self.match(pattern):
                with contextlib.suppress(FileNotFoundError):
                    changed, keep = os.lstat(p).st_mtime, ""
                    if has_checkout(p):
                        keep = "a git checkout"
                    elif mounted(p):
                        keep = "a mount point below"
                    elif kind == "result":
                        done = p + "/collected"
                        if not os.path.exists(done):
                            keep = "not collected"
                        elif now - os.lstat(done).st_mtime < days * 86400:
                            keep = f"younger than {days} days"
                    out.append((p, kind, disk_use(p), changed, keep))
        kept = [e[0] for e in out if e[4]]
        return [(*e[:4], e[4] or ("holds an entry that must stay"
                                  if any(k.startswith(e[0] + "/") for k in kept) else "")) for e in out]

    def plan(self, need):
        """What to delete so that need more bytes fit. Returns (list, room missing)."""
        entries = self.entries()
        used, space = disk_use(self.dir), free(self.dir)
        gone, freed = [], 0
        for e in entries:
            if e[1] == "result" and not e[4]:
                gone.append(e)

        def missing():
            return max(used - freed + need - self.quota, self.floor + need - space - freed)

        freed = sum(e[2] for e in gone)
        for e in sorted((e for e in entries if e[1] == "cache" and not e[4]), key=lambda e: e[3]):
            if missing() <= 0:
                break
            if not any(e[0].startswith(g[0] + "/") for g in gone):
                gone.append(e)
                freed += e[2]
        return gone, max(0, missing())

    def delete(self, entry):
        """Rename first, so that a half deleted build never looks like a build."""
        if at := mounted(entry[0]):
            say(f"not deleted {entry[0]}: {at} is a mount point")
            return
        trash = f"{self.dir}/{TRASH}"
        os.makedirs(trash, exist_ok=True)
        with contextlib.suppress(FileNotFoundError):
            os.rename(entry[0], f"{trash}/{time.time_ns()}")
            say(f"deleted {entry[0]} ({human(entry[2])})")

    def empty_trash(self):
        remove_tree(f"{self.dir}/{TRASH}")

    def make_room(self, need):
        """Call it with the lock held."""
        work, mark = self.dir + "/work", f"{self.dir}/{MARK}"
        if os.path.lexists(work):  # of a job that was killed
            if read(mark) != identity(work):
                raise Refused(f"{work} was not made by this tool; move it away")
            self.delete((work, "cache", disk_use(work)))
            if os.path.lexists(work):
                raise Refused(f"cannot delete {work}; unmount what is below it")
        with contextlib.suppress(FileNotFoundError):
            os.unlink(mark)
        self.empty_trash()
        gone, missing = self.plan(need)
        for e in gone:
            self.delete(e)
        self.empty_trash()
        if missing:
            raise NoRoom(f"{human(missing)} are missing for {human(need)} in {self.dir}, and "
                         "nothing more may be deleted; see bench_slot.py status")


# ---- commands -----------------------------------------------------------------

def cmd_init(a):
    root = os.path.realpath(a.root)
    if root in ("/", os.path.realpath(os.path.expanduser("~")), "/tmp", "/var/tmp"):
        raise Refused("the root must be a directory of its own: " + root)
    os.makedirs(root, exist_ok=True)
    path = f"{root}/{CONFIG}"
    if os.path.exists(path):
        raise Refused(path + " exists; edit it by hand")
    for name in ("work", TRASH, MARK):
        if os.path.lexists(f"{root}/{name}"):
            raise Refused(f"{root}/{name} exists; the tool would delete it")
    size(a.quota), size(a.floor)
    with open(path, "w") as f:
        json.dump({"quota": a.quota, "floor": a.floor, "rules": RULES}, f, indent=2)
        f.write("\n")
    print("wrote " + path)
    return 0


def cmd_status(a):
    root = Root(a.root)
    h = holder()
    if os.path.isdir(LOCK) and not abandoned(h):
        print("lock: " + (read(LOCK + "/owner").strip() or "held"))
        print("a job runs: the disk is not read, a walk would disturb it")
        return 0
    entries = root.entries()
    known = {e[0] for e in entries}
    print(f"{root.dir}: {human(disk_use(root.dir))} of {human(root.quota)}, "
          f"{human(free(root.dir))} free on the disk, {human(root.floor)} must stay free")
    print("lock: " + (read(LOCK + "/owner").strip() or "free")
          + (" (its process is gone)" if abandoned(holder()) else ""))
    for p, kind, n, changed, keep in entries:
        print("%8s  %s  %-6s  %s%s" % (human(n), time.strftime("%Y-%m-%d", time.localtime(changed)),
                                       kind, p, f"  ({keep})" if keep else ""))
    for name in sorted(os.listdir(root.dir)):
        p = f"{root.dir}/{name}"
        if name == "work":
            why = "of a job" if read(f"{root.dir}/{MARK}") == identity(p) else "not made by this tool"
            print("%8s  %-10s  %-6s  %s  (%s)" % (human(disk_use(p)), "", "work", p, why))
        elif name not in (CONFIG, TRASH, MARK) and not any((k + "/").startswith(p + "/") for k in known):
            print("%8s  %-10s  %-6s  %s" % (human(disk_use(p)), "", "other", p))
    return 0


def cmd_clean(a):
    root = Root(a.root)
    if a.apply:
        with lock("bench_slot clean", a.wait, "", root.claims):
            root.make_room(0)
        return 0
    gone, missing = root.plan(0)
    for p, kind, n, *_ in gone:
        print(f"{human(n):>8}  {kind:6}  {p}")
    print(f"{len(gone)} entries, {human(sum(e[2] for e in gone))}; --apply deletes them"
          + (f"; {human(missing)} would still be missing" if missing else ""))
    return 0


def cmd_run(a):
    if not a.command:
        raise Refused("run needs a command after --")
    root = Root(a.root)
    if ":" in root.dir:
        raise Refused("a ':' in the root path would split it in the lock file: " + root.dir)
    job = time.strftime("%Y%m%dT%H%M%S-") + str(os.getpid())
    place = f"{root.dir}/jobs/{job}"
    work = root.dir + "/work"
    limit = a.limit or 4 * a.need
    ctypes.CDLL(None).prctl(36, 1, 0, 0, 0)  # PR_SET_CHILD_SUBREAPER: daemons stay ours
    with lock(a.owner, a.wait, work, root.claims, job):
        root.make_room(a.need)
        os.makedirs(work)
        with open(f"{root.dir}/{MARK}", "w") as f:
            f.write(identity(work))
        os.makedirs(place + "/out")
        env = {**os.environ, "BENCH_JOB": job, "BENCH_WORK": work,
               "BENCH_OUT": place + "/out"}
        say(f"job {job}: {shlex.join(a.command)}")
        reason, over, start_free = [], threading.Event(), free(root.dir)
        end = time.monotonic() + 60 * a.time

        def watch(child):
            # Only statvfs: walking the tree would disturb a measurement.
            while not over.wait(1):
                now = free(root.dir)
                if time.monotonic() > end:
                    reason.append(f"longer than {a.time} minutes")
                elif start_free - now > limit:
                    reason.append(f"took more than {human(limit)} of disk")
                elif now < root.floor:
                    reason.append(f"less than {human(root.floor)} free on the disk")
                else:
                    continue
                for p in descendants(os.getpid()):
                    with contextlib.suppress(OSError):
                        os.kill(p, signal.SIGTERM)
                if over.wait(5):
                    return
                child.kill()
                return

        code = 1
        try:
            child = sp.Popen(a.command, cwd=work, env=env, start_new_session=True,
                             stdin=sp.DEVNULL)
            watcher = threading.Thread(target=watch, args=(child,), daemon=True)
            watcher.start()
            code = child.wait()
        except OSError as e:
            say(str(e))
            code = 127
        finally:
            for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
                signal.signal(s, signal.SIG_IGN)   # no signal may cut the clean-up and free the lock
            over.set()
            n = stop(lambda: descendants(os.getpid()) | users_of(work))
            if n:
                say(f"stopped {n} processes that the job left")
            remove_containers(job)
            root.delete((work, "cache", disk_use(work)))
            if not os.path.lexists(work):
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(f"{root.dir}/{MARK}")
            root.empty_trash()
            if reason:
                say("job stopped: " + reason[0])
            with open(place + "/out/job.json", "w") as f:
                json.dump({"job": job, "owner": a.owner, "command": a.command,
                           "exit": code, "stopped": reason[0] if reason else ""}, f)
        say(f"results: {place}/out")
    return STOPPED if reason else code if code >= 0 else 128 - code


def cmd_scratch(a):
    if not a.command:
        raise Refused("scratch needs a command after --")
    root = os.path.realpath(a.root)
    cache = os.path.realpath(a.cache or root + "/cache")
    job = time.strftime("%Y%m%dT%H%M%S-") + str(os.getpid())
    out = f"{root}/jobs/{job}/out"
    os.makedirs(out)
    slot, slot_lock = take_slot(root)
    work = f"{root}/slots/{slot}/work"
    host = lock(a.owner or "scratch " + job, a.wait, work, "", job) if a.lock else contextlib.nullcontext()
    with slot_lock, host:
        return scratch(a, root, cache, job, slot, work, out)


def scratch(a, root, cache, job, slot, work, out):
    for d in (work, work + "/tmp"):
        os.mkdir(d)  # fails when it exists: we delete only what we made
    mine = identity(work)
    ctypes.CDLL(None).prctl(36, 1, 0, 0, 0)  # PR_SET_CHILD_SUBREAPER: daemons stay ours
    env = {**cache_env(root, cache, slot), "BENCH_JOB": job, "BENCH_WORK": work, "BENCH_OUT": out,
           "TMPDIR": work + "/tmp"}
    say(f"job {job}: {shlex.join(a.command)}")
    code = 1
    try:
        code = sp.Popen(a.command, cwd=work, env=env, start_new_session=True,
                        stdin=sp.DEVNULL).wait()
    except OSError as e:
        say(str(e))
        code = 127
    finally:
        for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(s, signal.SIG_IGN)   # no signal may cut the clean-up
        n = stop(lambda: descendants(os.getpid()) | users_of(work))
        if n:
            say(f"stopped {n} processes that the job left")
        remove_containers(job)
        remove_images(job)
        keep = "--keep-work" if a.keep_work else ""
        if not keep and identity(work) != mine:
            keep = "it is not the directory that this run made"
        if not keep:
            try:
                save_files(work, out, a.save)
                save_checkouts(work, out)
            except (OSError, sp.SubprocessError, UnicodeError) as e:
                keep = f"could not save what is in it: {e}"
        if keep:
            say(f"not deleted {work}: {keep}")
        else:
            size_was = disk_use(work)
            remove_tree(work)
            if not os.path.lexists(work):
                say(f"deleted {work} ({human(size_was)})")
        trim(env["GOCACHE"], size(CACHE_LIMIT))
        with open(out + "/job.json", "w") as f:
            json.dump({"job": job, "owner": a.owner, "command": a.command, "exit": code}, f)
        say(f"results: {out}")
    return code if code >= 0 else 128 - code


def on_role(role, args):
    """Run this file on the host of a role. The job there survives the connection."""
    tools = os.path.dirname(os.path.abspath(__file__))
    target = sp.run([tools + "/hosts", "ssh", role], stdout=sp.PIPE, text=True).stdout.strip()
    if not target:
        raise Refused(f"no host for the role {role}; see tools/hosts list")

    def ssh(script, data=None):
        return sp.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", target,
                       "sh -c " + shlex.quote(script)], input=data, stdout=sp.PIPE)

    with open(os.path.abspath(__file__), "rb") as f:
        r = ssh('d=$(mktemp -d "${TMPDIR:-/tmp}/bench-slot.XXXXXX") && cat >"$d/slot" && echo "$d"',
                f.read())
    d = r.stdout.decode().strip()
    if r.returncode or not d:
        raise Refused("cannot reach the host of the role " + role)
    q = shlex.quote
    # sh -c '...; echo' and not a plain &, so that the exit code is on disk.
    inner = f"echo $$ >{q(d)}/pid; python3 {q(d)}/slot {shlex.join(args)}; echo $? >{q(d)}/exit"
    if ssh(f"nohup sh -c {q(inner)} >{q(d)}/log 2>&1 </dev/null &").returncode:
        raise Refused("cannot start the job on the host of the role " + role)
    seen, failed, pause = 0, 0, 1
    while True:
        r = ssh(f"e=$(cat {q(d)}/exit 2>/dev/null); if [ -z \"$e\" ]; then "
                f"if [ ! -d {q(d)} ]; then e=gone; "
                f"elif [ -f {q(d)}/pid ] && ! kill -0 \"$(cat {q(d)}/pid)\" 2>/dev/null; then "
                f"e=$(cat {q(d)}/exit 2>/dev/null); e=${{e:-gone}}; fi; fi; "
                f"tail -c +{seen + 1} {q(d)}/log 2>/dev/null; printf '\\001%s' \"$e\"")
        text, mark, code = r.stdout.rpartition(b"\1")
        if r.returncode or not mark:
            failed += 1
            if failed > 24:
                say(f"no connection for a while; the job goes on, its log is {d}/log on the host")
                return 1
        else:
            failed = 0
            pause = 1 if text else pause
            seen += len(text)
            sys.stdout.buffer.write(text)
            sys.stdout.flush()
            if code.strip() == b"gone":
                say(f"the job on the host is gone without an exit code; its log was {d}/log")
                return 1
            if code.strip():
                ssh(f"rm -rf {q(d)}")
                return int(code)
        time.sleep(pause)
        pause = min(30, 2 * pause)  # a login every second would disturb a measurement there


def main():
    argv = sys.argv[1:]
    if argv[:1] == ["--role"] and len(argv) > 2:
        return on_role(argv[1], argv[2:])
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    for name in ("init", "status", "clean", "run", "scratch"):
        p = sub.add_parser(name)
        p.add_argument("--root", required=True)
        if name == "init":
            p.add_argument("--quota", required=True)
            p.add_argument("--floor", default="10G")
        if name in ("clean", "run", "scratch"):
            p.add_argument("--wait", type=float, default=60)
        if name == "clean":
            p.add_argument("--apply", action="store_true")
        if name == "run":
            p.add_argument("--owner", required=True)
            p.add_argument("--need", type=size, default=size("2G"))
            p.add_argument("--limit", type=size)
            p.add_argument("--time", type=float, default=120)
            p.add_argument("command", nargs=argparse.REMAINDER)
        if name == "scratch":
            p.add_argument("--owner", default="")
            p.add_argument("--save", action="append", default=[])
            p.add_argument("--keep-work", action="store_true")
            p.add_argument("--cache")
            p.add_argument("--lock", action="store_true")
            p.add_argument("command", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    if a.verb in ("run", "scratch") and a.command[:1] == ["--"]:
        a.command = a.command[1:]
    for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        if signal.getsignal(s) != signal.SIG_IGN:  # keep what nohup set
            signal.signal(s, quit_once)
    try:
        return {"init": cmd_init, "status": cmd_status, "clean": cmd_clean, "run": cmd_run,
                "scratch": cmd_scratch}[a.verb](a)
    except Refused as e:
        say(str(e))
        return 2
    except NoRoom as e:
        say(str(e))
        return NO_ROOM


if __name__ == "__main__":
    sys.exit(main())
