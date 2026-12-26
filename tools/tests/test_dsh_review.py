"""Tests of tools/dsh-review. Fake dsh and bwrap; no model, no network.

Run: python3 -m unittest discover -s tools/tests -v
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

TOOL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dsh-review")
# The box is bubblewrap's work. The fake only drops its options.
BWRAP = '#!/bin/sh\nwhile [ "$1" != dsh ]; do shift; done\nexec "$@"\n'
DSH = """#!/usr/bin/env python3
import json, sys, time
sys.stdin.read()
for n in range(3):
    print(json.dumps({"type": "status", "phase": "step_end", "usage": {"inputTokens": 0, "outputTokens": 100000}}), flush=True)
    time.sleep(0.3)
print(json.dumps({"type": "final", "text": "Blockers: 0, Important: 0, Minor: 0", "reason": {"kind": "completed"}}))
"""


class DshReview(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="dsh-review-test-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        for name, text in (("bwrap", BWRAP), ("dsh", DSH), ("node", "#!/bin/sh\n")):
            self.write("bin/" + name, text)
            os.chmod(self.path("bin/" + name), 0o755)
        self.write("home/.dsh/.credentials.yaml", "x: 1\n")
        self.env = dict(os.environ, HOME=self.path("home"), PATH=self.path("bin") + os.pathsep + os.environ["PATH"],
                        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")
        self.git("init", "-q", "-b", "master", self.path("repo"), at=self.tmp)
        self.base = self.commit("int\nnxt_one(void)\n{\n    return 1;\n}\n\n\nint\nnxt_two(void)\n{\n    return nxt_one();\n}\n")
        self.head = self.commit("int\nnxt_one(void)\n{\n    return 2;\n}\n\n\nint\nnxt_two(void)\n{\n    return nxt_one();\n}\n")

    def path(self, name):
        return os.path.join(self.tmp, name)

    def write(self, name, text):
        os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
        with open(self.path(name), "w") as f:
            f.write(text)

    def git(self, *args, at=None):
        return subprocess.run(("git", "-C", at or self.path("repo"), "-c", "user.name=t", "-c", "user.email=t") + args,
                              env=self.env, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, text):
        self.write("repo/src/nxt_a.c", text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")
        return self.git("rev-parse", "HEAD")

    def run_tool(self, *args):
        return subprocess.run([TOOL, "--repo", self.path("repo"), "--base", self.base, "--out", self.path("out"),
                               "--peak", *args, self.head], env=self.env, capture_output=True, text=True, timeout=60)

    def result(self):
        with open(self.path("out/result.json")) as f:
            return json.load(f)

    def test_dry_run_packs_the_change_and_its_user(self):
        r = self.run_tool("--dry")
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.path("out/job/pack.txt")) as f:
            pack = f.read()
        self.assertIn("----- src/nxt_a.c:1-5 nxt_one", pack)
        self.assertIn("nxt_two", pack)
        with open(self.path("out/job/before/nxt_a.c")) as f:
            self.assertIn("return 1;", f.read())
        self.assertFalse(os.path.exists(self.path("out/events.jsonl")))

    def test_tests_are_packed_when_the_change_touches_them(self):
        self.write("repo/test/test_a.py", "def test_a():\n    pass\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "test", "-m", "Reviewed-by: Somebody")
        self.head = self.git("rev-parse", "HEAD")
        r = self.run_tool("--dry")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(self.path("out/job/tests-after/test_a.py")))
        self.assertFalse(os.path.exists(self.path("out/job/tests-before")))
        with open(self.path("out/job/pack.txt")) as f:
            self.assertNotIn("Somebody", f.read().split("===== DIFF")[0])

    def test_base_on_a_release_branch(self):
        self.git("update-ref", "refs/remotes/origin/master", self.base)
        self.git("checkout", "-q", "-b", "rel")
        older = self.commit("int\nnxt_one(void)\n{\n    return 3;\n}\n")
        self.head = self.commit("int\nnxt_one(void)\n{\n    return 4;\n}\n")
        r = subprocess.run([TOOL, "--repo", self.path("repo"), "--release", older, "--out", self.path("out"),
                            "--dry", self.head], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"base {older[:10]}, 1 commit(s)", r.stdout)

    def test_another_model_does_not_pass(self):
        if not shutil.which("zstd"):
            self.skipTest("no zstd")
        line = {"type": "request/header", "data": {"header": {"config": {"model": "other", "reasoningEffort": "max"}}}}
        final = {"type": "final", "text": "ok", "reason": {"kind": "completed"}}
        step = {"type": "status", "phase": "step_end", "usage": {"inputTokens": 1, "outputTokens": 1}}
        out = json.dumps(step) + "\n" + json.dumps(final) + "\n"
        self.write("bin/dsh", "#!/usr/bin/env python3\nimport os, subprocess, sys\nsys.stdin.read()\n"
                   "d = os.environ['DSH_HOME'] + '/sessions/x/s'\nos.makedirs(d)\n"
                   f"subprocess.run(['zstd', '-q', '-o', d + '/session.v4.jsonl.zstd'], input={json.dumps(line)!r}.encode())\n"
                   f"sys.stdout.write({out!r})\n")
        env = dict(self.env)
        env["DSH_HOME"] = self.path("out/dsh-home")   # the fake bwrap drops --setenv
        self.env = env
        r = self.run_tool("--cap", "1")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(self.result()["end"], "wrong model")

    def test_complete_run(self):
        r = self.run_tool("--cap", "1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.result()["end"], "completed")
        self.assertEqual(self.result()["steps"], 3)
        version = self.result()["version"]
        self.assertRegex(version, r"^v1 \([0-9a-f]{8}\)$")
        with open(self.path("out/report.md")) as f:
            self.assertTrue(f.readline().startswith(f"Review: dsh-review {version}, pack, deepseek-flash max"))
        with open(self.path("out/events.jsonl")) as f:
            self.assertEqual(json.loads(f.readline())["version"], version)

    def test_review_version_is_an_argument(self):
        r = self.run_tool("--cap", "1", "--review-version", "7")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(self.result()["version"], r"^v7 \(")

    def test_cost_limit_stops_the_run(self):
        # One step is $0.06 (twice that in the double price hours).
        r = self.run_tool("--cap", "0.05")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(self.result()["end"], "cost limit")
        self.assertEqual(self.result()["steps"], 1)

    def test_unreadable_usage_stops_the_run(self):
        final = {"type": "final", "text": "ok", "reason": {"kind": "completed"}}
        step = {"type": "status", "phase": "step_end"}
        cases = {"no usage": [step], "empty": [dict(step, usage={})],
                 "a string": [dict(step, usage={"inputTokens": "5", "outputTokens": 1})],
                 "negative": [dict(step, usage={"inputTokens": 5, "outputTokens": -1})],
                 "not a dict": [dict(step, usage=7)], "no step at all": []}
        for name, events in cases.items():
            with self.subTest(name):
                lines = "".join(json.dumps(e) + "\n" for e in events + [final])
                self.write("bin/dsh", "#!/usr/bin/env python3\nimport sys\nsys.stdin.read()\n"
                           f"sys.stdout.write({lines!r})\n")
                shutil.rmtree(self.path("out"), ignore_errors=True)
                r = self.run_tool("--cap", "1")
                self.assertEqual(r.returncode, 1, r.stderr)
                self.assertEqual(r.stderr, "")
                self.assertEqual(self.result()["end"], "bad usage")

    def test_full_run_uses_a_worktree(self):
        r = self.run_tool("--full", "--cap", "1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD", at=self.path("out/job")), self.head)

    def test_the_same_folder_is_not_used_twice(self):
        self.assertEqual(self.run_tool("--dry").returncode, 0)
        r = self.run_tool("--cap", "1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("exists", r.stderr)


if __name__ == "__main__":
    unittest.main()
