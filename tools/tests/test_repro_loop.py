"""Tests of tools/repro-loop.py with shell one-liners as the reproducer. Nothing touches the network."""
import json, os, shutil, subprocess, sys, tempfile, unittest

TOOL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "repro-loop.py")


class ReproLoopTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="repro-loop-test-")
        self.addCleanup(shutil.rmtree, self.tmp)
        self.out = os.path.join(self.tmp, "out")

    def loop(self, script, *opts):
        cores = os.path.join(self.tmp, "cores")
        os.makedirs(cores, exist_ok=True)
        r = subprocess.run([sys.executable, TOOL, "--out", self.out, "--core-dir", cores, *opts,
                            "--", "sh", "-c", script],
                           capture_output=True, text=True, cwd=self.tmp, timeout=60)
        with open(os.path.join(self.out, "summary.json")) as f:
            return r, json.load(f)

    def test_passing_runs_leave_nothing(self):
        r, s = self.loop("true", "-n", "3")
        self.assertEqual((r.returncode, s["runs"], s["failed"]), (0, 3, 0), r.stdout)
        self.assertEqual(os.listdir(self.out), ["summary.json"])

    def test_counts_and_keeps_failed_runs(self):
        r, s = self.loop('[ "$REPRO_RUN" != 2 ]', "-n", "3")
        self.assertEqual((r.returncode, s["failed"], s["signatures"]), (1, 1, {"exit 1": [2]}), r.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.out, "run-002", "output.txt")))

    def test_a_crash_in_a_log_fails_a_run_that_exits_0(self):
        r, s = self.loop("echo 'app process 1 exited on signal 11' >unit.log", "-n", "1")
        self.assertEqual((r.returncode, s["signatures"]), (1, {"exited on signal 11": [1]}), r.stdout)

    def test_a_core_file_fails_the_run(self):
        r, s = self.loop(": >core", "-n", "1")
        self.assertEqual(s["signatures"], {"core": [1]}, r.stdout)

    def test_earlier_cores_are_saved_before_the_first_run(self):
        os.mkdir(os.path.join(self.tmp, "cores"))
        with open(os.path.join(self.tmp, "cores", "core.app.1000.x.1.2"), "w") as f:
            f.write("old")
        r, _ = self.loop("true", "-n", "1")
        with open(os.path.join(self.out, "earlier-cores", "core.app.1000.x.1.2")) as f:
            self.assertEqual(f.read(), "old", r.stdout)

    def test_a_python_file_named_core_is_not_a_core(self):
        r, s = self.loop(": >core.py", "-n", "1")
        self.assertEqual((r.returncode, s["failed"]), (0, 0), r.stdout)

    def test_a_directory_argument_is_relative_to_the_start(self):
        os.mkdir(os.path.join(self.tmp, "tree"))
        r = subprocess.run([sys.executable, TOOL, "--out", self.out, "-n", "1", "--",
                            "sh", "-c", 'test -d "$1"', "sh", "tree"],
                           capture_output=True, text=True, cwd=self.tmp, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_a_hang_is_killed_with_its_children(self):
        r, s = self.loop("sleep 30 & echo $! >pid; wait", "-n", "1", "--timeout", "1")
        self.assertEqual(s["signatures"], {"hang": [1]}, r.stdout)
        with open(os.path.join(self.out, "run-001", "pid")) as f:
            pid = f.read().strip()
        state = subprocess.run(["ps", "-o", "stat=", "-p", pid], capture_output=True, text=True).stdout.strip()
        self.assertIn(state[:1], ("", "Z"))

    def test_stop_after(self):
        r, s = self.loop("false", "-n", "5", "--stop-after", "2")
        self.assertEqual((s["runs"], s["failed"]), (2, 2), r.stdout)

    def test_usage_errors_exit_2(self):
        for args in ([], ["-n", "0", "--", "true"], ["--binary", "/nonexistent", "--", "true"],
                     ["--out", self.tmp, "--", "true"],
                     ["--out", self.out, "--core-dir", self.tmp + "/none", "--", "/nonexistent"]):
            r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, cwd=self.tmp)
            self.assertEqual(r.returncode, 2, f"{args}: {r.stdout}{r.stderr}")


if __name__ == "__main__":
    unittest.main()
