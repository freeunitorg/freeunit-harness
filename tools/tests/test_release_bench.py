"""Tests of tools/release-bench.py without a host, a build or the network.

Run: python3 -m unittest discover -s tools/tests -v
"""
import json, math, os, random, shutil, subprocess, sys, tempfile, unittest

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOLS, "release-bench"))
import judge

TOOL = os.path.join(TOOLS, "release-bench.py")
CASES = ["static-ka", "tls-ka"]


def rows(slow=0.0, noise=0.2, rounds=12, number=1, cases=CASES, only="instr", seed=1):
    rnd = random.Random(seed)
    out = []
    for case in cases:
        for r in range(rounds):
            for v in ("a1", "b1", "a2"):
                row = {"pass": number, "round": r, "v": v, "case": case}
                for m in ("instr", "cpu_us", "wall_us"):
                    row[m] = 100 * (1 + rnd.uniform(-noise, noise) / 100)
                    if v == "b1" and m == only:
                        row[m] *= 1 + slow / 100
                out.append(row)
    return out


def host(rows_, **over):
    ok = [{"v": "b1", "reloads": 20, "errors": []}]
    return {"metric": "instr", "rows": rows_, "errors": [], "crashes": [], "left": [], "restart": ok, **over}


class JudgeTest(unittest.TestCase):
    def answer(self, *hosts):
        return judge.verdict({"h%d" % i: h for i, h in enumerate(hosts)}, CASES)

    def test_interval_has_95_percent_coverage(self):
        for n in range(6, 40):
            q = list(range(1, n + 1))
            _, low, _ = judge.interval(q)
            tail = lambda k: 2 * sum(math.comb(n, i) for i in range(k)) / 2 ** n
            self.assertLessEqual(tail(low), 0.05)
            self.assertGreater(tail(low + 1), 0.05)
        self.assertEqual(judge.interval(range(5))[1:], (-math.inf, math.inf))

    def test_equal_builds_are_a_yes(self):
        self.assertEqual(self.answer(host(rows()))[0], "yes")

    def test_a_slowdown_on_one_host_is_a_no(self):
        answer, reasons, _ = self.answer(host(rows()), host(rows(slow=2)))
        self.assertEqual(answer, "no")
        self.assertIn("slower: static-ka on h1", reasons[0])

    def test_a_faster_candidate_is_a_yes(self):
        self.assertEqual(self.answer(host(rows(slow=-5)))[0], "yes")

    def test_wall_time_alone_can_accuse(self):
        self.assertEqual(self.answer(host(rows(slow=8, only="wall_us")))[0], "no")

    def test_only_the_last_pass_counts(self):
        both = rows(slow=2) + rows(number=2, rounds=24)
        self.assertEqual(self.answer(host(both))[0], "yes")

    def test_noise_is_unknown_unless_another_host_clears_the_case(self):
        loud = rows(noise=8)
        self.assertEqual(self.answer(host(loud))[0], "unknown")
        self.assertEqual(self.answer(host(loud), host(rows()))[0], "yes")

    def test_a_crash_of_the_candidate_is_a_no_and_of_the_base_is_not(self):
        for v, want in (("b1", "no"), ("a1", "yes")):
            h = host(rows(), crashes=[{"v": v, "line": "process 1 exited on signal 11"}])
            self.assertEqual(self.answer(h)[0], want)

    def test_a_case_that_fails_on_both_sides_is_not_the_candidates_fault(self):
        def err(v):
            return {"v": v, "case": "tls-ka", "error": "answers 500"}
        only_tls = rows(cases=["static-ka"])
        self.assertEqual(self.answer(host(only_tls, errors=[err("b1")]))[0], "no")
        self.assertEqual(self.answer(host(only_tls, errors=[err("b1"), err("a1")]))[0], "unknown")

    def test_what_was_not_measured_is_unknown(self):
        self.assertEqual(self.answer(host(rows(cases=["tls-ka"])))[0], "unknown")
        self.assertEqual(self.answer(host(rows(), restart=[]))[0], "unknown")


class CheckTest(unittest.TestCase):
    """--check against a local repository."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="release-bench-test-")
        self.addCleanup(shutil.rmtree, self.root)
        self.src = self.root + "/src"
        os.makedirs(self.src + "/src")
        self.git("init", "-q", "-b", "main")
        self.git("config", "uploadpack.allowAnySHA1InWant", "true")
        self.benched = self.commit("src/a.c", "int a;")

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", self.src,
                               *args], check=True, stdout=subprocess.PIPE, text=True).stdout.strip()

    def commit(self, path, text):
        with open(os.path.join(self.src, path), "w") as f:
            f.write(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", path)
        return self.git("rev-parse", "HEAD")

    def result(self, full=True, slow=0.0):
        os.makedirs(self.root + "/out/run1", exist_ok=True)
        with open(self.root + "/out/run1/summary.json", "w") as f:
            json.dump({"version": "1.0.1", "candidate": self.benched, "base_name": "1.0.0",
                       "base": "0" * 40, "cases": CASES, "roles": ["x"], "full": full,
                       "hosts": {"x": host(rows(slow=slow))}}, f)

    def check(self, sha):
        env = dict(os.environ, RELEASE_BENCH_RESULTS=self.root + "/out", REPO_URL=self.src,
                   LAB_ENV=self.root + "/none")
        return subprocess.run([sys.executable, TOOL, "--check", sha], env=env, text=True,
                              capture_output=True, timeout=30)

    def test_check(self):
        os.makedirs(self.root + "/out")
        self.assertEqual(self.check(self.benched).returncode, 1)
        self.result(full=False)
        self.assertEqual(self.check(self.benched).returncode, 1)
        self.result()
        r = self.check(self.benched)
        self.assertEqual((r.returncode, "YES from run run1" in r.stdout), (0, True), r)
        text_only = self.commit("CHANGES", "one entry")
        self.assertEqual(self.check(text_only).returncode, 0)
        code = self.commit("src/a.c", "int b;")
        self.assertEqual(self.check(code).returncode, 1)

    def test_check_repeats_a_no(self):
        self.result(slow=4)
        self.assertEqual(self.check(self.benched).returncode, 1)


class SettingsTest(unittest.TestCase):
    def test_the_shared_reader_accepts_every_role_key_strictly(self):
        with tempfile.NamedTemporaryFile("w", suffix=".env") as f:
            for name in ("DIR", "IMAGE", "OHA", "PHP"):
                f.write("ARM_BENCH_%s=x-%s\n" % (name, name))
            f.write("RELEASE_BENCH_ROLES='arm lab'\n")
            f.flush()
            script = '. "$1/lib/env.sh"; lab_env_load --strict && echo "$ARM_BENCH_OHA"'
            r = subprocess.run(["sh", "-c", script, "sh", TOOLS], text=True, capture_output=True,
                               env={**os.environ, "LAB_ENV": f.name, "LAB_HARNESS": "/none"})
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "x-OHA\n", ""))


if __name__ == "__main__":
    unittest.main()
