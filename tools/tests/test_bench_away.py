"""Tests for tools/bench-away.py: the plan, and what it refuses."""
import importlib.util
import os
import subprocess as sp
import sys
import tempfile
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

    def test_64_cores_with_caches_of_8_are_the_same(self):
        self.assertEqual(away.stages("full", 64, TREES, True, 8, 1), away.stages("full", 64, TREES, True))

    def test_caches_of_3_cores_are_not_cut(self):
        # EPYC 7401P: 24 cores, 3 in each L3 cache, 4 NUMA nodes
        plan = {p[0]: p[3] for p in away.stages("full", 24, TREES, True, 3, 4)}
        self.assertEqual(plan["static"]["NS"], "1 3 6 12")
        self.assertEqual(plan["locks"]["NS"], "1 6 12")
        self.assertEqual(plan["static"]["LOADGENS"], 2)  # one in each node of the load
        self.assertIn("profile-6", plan)

    def test_what_is_missing_is_left_out(self):
        names = [p[0] for p in away.stages("full", 64, ["base", "head"], False)]
        self.assertEqual(names, ["static", "conn", "capp", "tls", "tlsnew", "locks"])


class Machine(unittest.TestCase):
    def test_cores_and_l3(self):
        with tempfile.TemporaryDirectory() as base:
            def put(cpu, name, text):
                path = f"{base}/cpu{cpu}/{name}"
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as f:
                    f.write(text + "\n")
            for cpu in range(12):  # 6 cores with SMT, 3 cores in each cache
                put(cpu, "topology/thread_siblings_list", f"{cpu % 6},{cpu % 6 + 6}")
            self.assertEqual(away.cores_and_l3(base), (6, 0))
            for cpu in range(12):
                put(cpu, "cache/index3/shared_cpu_list", "0-2,6-8" if cpu % 6 < 3 else "3-5,9-11")
            self.assertEqual(away.cores_and_l3(base), (6, 3))


class Refusals(unittest.TestCase):
    def test_host_wants_disposable(self):
        r = sp.run([sys.executable, TOOL, "host"], stderr=sp.PIPE, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn("--disposable", r.stderr)


if __name__ == "__main__":
    unittest.main()
