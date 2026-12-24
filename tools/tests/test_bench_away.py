"""Tests for tools/bench-away.py: the plan, and what it refuses."""
import importlib.util
import os
import subprocess as sp
import sys
import unittest

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bench-away.py")
spec = importlib.util.spec_from_file_location("bench_away", TOOL)
away = importlib.util.module_from_spec(spec)
spec.loader.exec_module(away)

TREES = ["base", "h2", "h2base", "head"]


class Plan(unittest.TestCase):
    def test_load_and_server_never_share_a_core(self):
        for cores in (2, 4, 32, 48, 64, 160):
            for name, _, _, s in away.stages("full", cores, TREES, True):
                top = max(map(int, str(s.get("NS", s.get("N"))).split()))
                self.assertLessEqual(top + s["LOAD_CORES"], cores, (cores, name))

    def test_64_cores(self):
        plan = away.stages("full", 64, TREES, True)
        self.assertEqual(plan[0][3]["NS"], "1 2 4 8 16 24 32")
        self.assertLess(sum(p[2] for p in plan), 200)  # minutes; the docs promise about three hours

    def test_what_is_missing_is_left_out(self):
        names = [p[0] for p in away.stages("full", 64, ["base", "head"], False)]
        self.assertEqual(names, ["static", "conn", "capp", "tls", "tlsnew", "locks"])


class Refusals(unittest.TestCase):
    def test_host_wants_disposable(self):
        r = sp.run([sys.executable, TOOL, "host"], stderr=sp.PIPE, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn("--disposable", r.stderr)


if __name__ == "__main__":
    unittest.main()
