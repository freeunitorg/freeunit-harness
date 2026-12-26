"""Tests for tools/bench_slot.py: the lock, the clean-up after a job, what may be deleted."""
import json
import os
import signal
import subprocess as sp
import sys
import tempfile
import time
import unittest

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bench_slot.py")


class BenchSlot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.root, self.lock = self.tmp + "/root", self.tmp + "/lock"
        self.env = {**os.environ, "BENCH_LOCK": self.lock}
        self.assertEqual(self.slot("init", "--quota", "50M", "--floor", "1M").returncode, 0)

    def argv(self, verb, *args):
        return [sys.executable, TOOL, verb, "--root", self.root, *args]

    def slot(self, verb, *args):
        return sp.run(self.argv(verb, *args), env=self.env, stdout=sp.PIPE, stderr=sp.STDOUT,
                      text=True, timeout=60)

    def job(self, script, *options, wait="0"):
        return self.argv("run", "--owner", "test", "--need", "1M", "--wait", wait, *options,
                         "--", "sh", "-c", script)

    def run_job(self, script, *options):
        return sp.run(self.job(script, *options), env=self.env, stdout=sp.PIPE,
                      stderr=sp.STDOUT, text=True, timeout=60)

    def start(self, script, **kw):
        p = sp.Popen(self.job(script, **kw), env=self.env, stderr=sp.DEVNULL)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        return p

    def until(self, condition):
        end = time.time() + 20
        while not condition():
            self.assertLess(time.time(), end, "timed out")
            time.sleep(0.02)

    def put(self, path, mib=0, age_days=0):
        path = f"{self.root}/{path}"
        os.makedirs(path, exist_ok=True)
        with open(path + "/data", "wb") as f:
            f.write(os.urandom(mib << 20))
        if age_days:
            os.utime(path, (time.time() - age_days * 86400,) * 2)
        return path

    def rules(self, *rules):
        with open(self.root + "/bench-root.json", "w") as f:
            json.dump({"quota": "50M", "floor": "1M", "rules": list(rules)}, f)

    def collected(self, path, days):
        with open(path + "/collected", "w"):
            pass
        os.utime(path + "/collected", (time.time() - days * 86400,) * 2)

    def works(self):
        return [n for n in os.listdir(self.root) if n in ("work", ".bench-slot-trash")]

    def gone(self, pid):
        try:
            with open(f"/proc/{pid}/stat") as f:
                return f.read().rpartition(")")[2].split()[0] == "Z"
        except OSError:
            return True

    def test_job_keeps_results_and_deletes_work(self):
        r = self.run_job('echo b >build; echo r >"$BENCH_OUT/r"; exit 7')
        self.assertEqual(r.returncode, 7, r.stdout)
        self.assertEqual(self.works(), [])
        self.assertFalse(os.path.exists(self.lock))
        job = os.listdir(self.root + "/jobs")[0]
        self.assertEqual(sorted(os.listdir(f"{self.root}/jobs/{job}/out")), ["job.json", "r"])

    def test_mode_of_the_root_stays(self):
        os.chmod(self.root, 0o755)  # an application under nobody must reach its tree
        self.assertEqual(self.run_job("true").returncode, 0)
        self.assertEqual(os.stat(self.root).st_mode & 0o777, 0o755)

    def test_daemon_is_stopped(self):
        self.run_job(f"setsid sh -c 'echo $$ >{self.tmp}/pid; trap \"\" TERM; "
                     f"while :; do sleep 1; done' & while ! [ -s {self.tmp}/pid ]; do :; done")
        with open(self.tmp + "/pid") as f:
            self.assertTrue(self.gone(int(f.read())))

    def test_second_job_is_refused_then_waits(self):
        first = self.start("sleep 60")
        self.until(lambda: os.path.exists(self.lock + "/holder"))
        r = self.run_job("true")
        self.assertEqual(r.returncode, 75, r.stdout)
        second = self.start("true", wait="1")
        time.sleep(0.5)
        self.assertIsNone(second.poll())
        first.send_signal(signal.SIGTERM)
        self.assertEqual(second.wait(30), 0)
        self.assertEqual(first.wait(30), 128 + signal.SIGTERM)

    def test_jobs_never_overlap(self):
        script = (f"mkdir {self.tmp}/one || touch {self.tmp}/overlap; sleep 0.1; "
                  f"rmdir {self.tmp}/one")
        for p in [self.start(script, wait="1") for _ in range(6)]:
            self.assertEqual(p.wait(60), 0)
        self.assertFalse(os.path.exists(self.tmp + "/overlap"))

    def test_killed_run_is_cleaned_up_by_the_next(self):
        # The daemon has no trace of the job in its environment, like unitd.
        # The copy keeps its name: in uutils (Ubuntu 26.04) that name selects the tool.
        p = self.start(f"cp $(command -v sleep) sleep; env -i setsid ./sleep 300 & "
                       f"echo $! >{self.tmp}/pid; sleep 300")
        self.until(lambda: os.path.exists(self.tmp + "/pid") and self.pid())
        time.sleep(0.3)
        p.kill()
        p.wait()
        self.assertFalse(self.gone(self.pid()))
        self.assertEqual(len(self.works()), 1)
        r = self.run_job("true")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("took over", r.stdout)
        self.assertTrue(self.gone(self.pid()))

    def pid(self):
        with open(self.tmp + "/pid") as f:
            return int(f.read() or 0)

    def test_lock_without_a_process_is_never_taken(self):
        os.mkdir(self.lock)
        with open(self.lock + "/owner", "w") as f:
            f.write("somebody\n")
        r = self.run_job("true")
        self.assertEqual(r.returncode, 75)
        self.assertIn("somebody", r.stdout)
        self.assertTrue(os.path.exists(self.lock))

    def test_claims_of_others_count(self):
        claims = self.tmp + "/claims"
        os.mkdir(claims)
        with open(self.root + "/bench-root.json", "w") as f:
            json.dump({"quota": "50M", "floor": "1M", "claims": claims, "rules": []}, f)
        r = self.run_job(f"ls {claims}")
        self.assertIn("CLAIMED-bench-slot-", r.stdout)
        self.assertEqual(os.listdir(claims), [])
        with open(claims + "/CLAIMED-x", "w"):
            pass
        r = self.run_job("true")
        self.assertEqual(r.returncode, 75)
        self.assertIn("CLAIMED-x", r.stdout)
        old = time.time() - 80 * 3600
        os.utime(claims + "/CLAIMED-x", (old, old))
        self.assertEqual(self.run_job("true").returncode, 0)

    def test_role_runs_there_and_returns_the_exit_code(self):
        # The stub ssh drops the host and runs the command here.
        os.mkdir(self.tmp + "/bin")
        with open(self.tmp + "/bin/ssh", "w") as f:
            f.write('#!/bin/sh\nwhile [ "$1" = -o ]; do shift 2; done\nshift\nexec sh -c "$*"\n')
        os.chmod(self.tmp + "/bin/ssh", 0o755)
        with open(self.tmp + "/lab.env", "w") as f:
            f.write("ARM_HOST=box.example\n")
        env = {**self.env, "LAB_ENV": self.tmp + "/lab.env", "TMPDIR": self.tmp,
               "PATH": self.tmp + "/bin:" + os.environ["PATH"]}
        job = self.job("echo 'a  b'; exit 9")
        r = sp.run([*job[:2], "--role", "arm", *job[2:]], env=env, stdout=sp.PIPE,
                   stderr=sp.STDOUT, text=True, timeout=60)
        self.assertEqual(r.returncode, 9, r.stdout)
        self.assertIn("a  b\n", r.stdout)
        self.assertEqual([n for n in os.listdir(self.tmp) if n.startswith("bench-slot.")], [])

    def test_disk_limit_stops_the_job(self):
        r = self.run_job("dd if=/dev/urandom of=big bs=1M count=30 2>/dev/null; sync; sleep 30",
                         "--limit", "10M")
        self.assertEqual(r.returncode, 76, r.stdout)
        self.assertIn("of disk", r.stdout)
        self.assertEqual(self.works(), [])

    def test_time_limit_stops_the_job(self):
        r = self.run_job("sleep 30", "--time", "0.01")
        self.assertEqual(r.returncode, 76, r.stdout)

    def test_a_cache_entry_that_is_a_file_is_deleted(self):
        self.rules({"path": "cache/*", "kind": "cache"})
        os.makedirs(self.root + "/cache")
        with open(self.root + "/cache/a.tar", "wb") as f:
            f.write(os.urandom(45 << 20))
        r = sp.run(self.argv("run", "--owner", "test", "--need", "15M", "--wait", "0", "--", "true"),
                   env=self.env, stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertFalse(os.path.exists(self.root + "/cache/a.tar"))

    def test_one_signal_during_the_clean_up_keeps_the_lock_until_it_is_done(self):
        # The command ends and leaves a process that ignores TERM: stop() waits for it.
        p = self.start("(trap '' TERM; exec sleep 30) & echo $! >pid; mv pid ..")
        self.until(lambda: os.path.exists(self.root + "/pid"))
        time.sleep(1)
        p.terminate()
        self.assertEqual(p.wait(timeout=30), 0)
        with open(self.root + "/pid") as f:
            self.assertTrue(self.gone(int(f.read())))
        self.assertEqual(self.works(), [])

    def test_oldest_cache_goes_first_and_only_as_needed(self):
        self.rules({"path": "trees/*", "kind": "cache"})
        old, new = self.put("trees/old", 20, 9), self.put("trees/new", 20, 1)
        other = self.put("notes", 5)
        r = self.run_job("true", "--need", "15M")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual([os.path.exists(p) for p in (old, new, other)], [False, True, True])

    def test_no_room(self):
        self.rules({"path": "trees/*", "kind": "cache"})
        self.put("notes", 45)
        r = self.run_job(f"touch {self.tmp}/ran", "--need", "15M")
        self.assertEqual(r.returncode, 74, r.stdout)
        self.assertFalse(os.path.exists(self.tmp + "/ran"))
        self.assertFalse(os.path.exists(self.lock))

    def test_result_goes_only_when_collected_and_old(self):
        self.rules({"path": "runs/*", "kind": "result", "days": 14})
        paths = [self.put("runs/" + n, 0, 90) for n in ("uncollected", "young", "old")]
        self.collected(paths[1], 2)
        self.collected(paths[2], 20)
        self.assertIn("runs/old", self.slot("clean").stdout)
        self.assertTrue(os.path.exists(paths[2]), "clean without --apply deleted")
        self.assertEqual(self.slot("clean", "--apply").returncode, 0)
        self.assertEqual([os.path.exists(p) for p in paths], [True, True, False])

    def test_checkout_and_link_stay(self):
        self.rules({"path": "trees/*", "kind": "cache"})
        self.put("trees/work", 45)
        os.mkdir(self.root + "/trees/work/.git")
        outside = self.tmp + "/outside"
        os.makedirs(outside + "/x")
        os.symlink(outside, self.root + "/link")
        self.assertEqual(self.run_job("true", "--need", "15M").returncode, 74)
        self.assertTrue(os.path.exists(self.root + "/trees/work/data"))
        self.rules({"path": "link/*", "kind": "cache"}, {"path": "trees/*", "kind": "cache"})
        self.run_job("true", "--need", "15M")
        self.assertTrue(os.path.exists(outside + "/x"))

    def test_bad_roots_are_refused(self):
        for path in ("../x", "/etc", "*", "a/**", "a//b"):
            self.rules({"path": path, "kind": "cache"})
            self.assertEqual(self.slot("clean").returncode, 2, path)
        os.unlink(self.root + "/bench-root.json")
        self.assertEqual(self.slot("clean", "--apply").returncode, 2)
        self.assertEqual(self.run_job("true").returncode, 2)


    def test_foreign_work_directory_is_not_deleted(self):
        other = self.tmp + "/other"
        os.makedirs(other + "/work/keep")
        r = sp.run([sys.executable, TOOL, "init", "--root", other, "--quota", "50M"], env=self.env,
                   stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=60)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.put("work", 0)
        for r in (self.slot("clean", "--apply"), self.run_job("true")):
            self.assertEqual(r.returncode, 2, r.stdout)
        self.assertTrue(os.path.exists(self.root + "/work/data"))

    def test_work_made_after_a_job_is_not_deleted(self):
        self.assertEqual(self.run_job("true").returncode, 0)
        self.put("work", 0)
        self.assertEqual(self.run_job("true").returncode, 2)
        self.assertTrue(os.path.exists(self.root + "/work/data"))

    def test_second_signal_does_not_free_the_lock_early(self):
        p = self.start(f"trap '' TERM; echo $$ >{self.tmp}/pid; while :; do sleep 1; done")
        self.until(lambda: os.path.exists(self.tmp + "/pid") and self.pid())
        p.send_signal(signal.SIGTERM)
        time.sleep(1)
        p.send_signal(signal.SIGTERM)
        p.wait(30)
        self.assertTrue(self.gone(self.pid()))
        self.assertEqual(self.works(), [])

    def test_kept_result_keeps_its_parent(self):
        self.rules({"path": "trees/*", "kind": "cache"},
                   {"path": "trees/*/results", "kind": "result", "days": 14})
        self.put("trees/a/results", 0)
        self.put("trees/a", 45)
        self.assertEqual(self.run_job("true", "--need", "15M").returncode, 74)
        self.assertTrue(os.path.exists(self.root + "/trees/a/results/data"))

    def test_own_claim_of_a_dead_job_is_stale(self):
        claims = self.tmp + "/claims"
        os.mkdir(claims)
        with open(self.root + "/bench-root.json", "w") as f:
            json.dump({"quota": "50M", "floor": "1M", "claims": claims, "rules": []}, f)
        with open(claims + "/CLAIMED-bench-slot-1", "w") as f:
            f.write("format=perflab-1\npid=999999999\nstart=1\nboot=x\nexpires=9999999999\n")
        self.assertEqual(self.run_job("true").returncode, 0)

    def test_shell_kits_drop_a_dead_lock_the_same_way(self):
        def func(path):
            with open(os.path.join(os.path.dirname(TOOL), path)) as f:
                t = f.read()
            i = t.index("drop_dead_lock() {")
            return t[i:t.index("\n}\n", i)]
        self.assertEqual(func("perf-lab/remote.sh"), func("perf-lab/scaling/run.sh"))

    def test_nested_checkout_stays(self):
        self.rules({"path": "trees/*", "kind": "cache"})
        self.put("trees/grp/repo/.git", 0)
        self.put("trees/grp", 45)
        self.assertEqual(self.run_job("true", "--need", "15M").returncode, 74)
        self.assertTrue(os.path.exists(self.root + "/trees/grp/data"))

    def test_clean_up_leaves_files_behind_a_link_alone(self):
        outside = self.tmp + "/outside"
        with open(outside, "w"):
            pass
        os.chmod(outside, 0o644)
        r = self.run_job(f"mkdir ro none && ln -s {outside} ro/link && chmod 500 ro && chmod 0 none; exit 3")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertEqual(os.stat(outside).st_mode & 0o777, 0o644)
        self.assertEqual(self.works(), [])

    def test_dead_perflab_claim_expires(self):
        claims = self.tmp + "/claims"
        os.mkdir(claims)
        with open(self.root + "/bench-root.json", "w") as f:
            json.dump({"quota": "50M", "floor": "1M", "claims": claims, "rules": []}, f)
        with open(claims + "/CLAIMED-perflab-1", "w") as f:
            f.write("format=perflab-1\npid=999999999\nexpires=1\n")
        r = self.run_job("true")
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
