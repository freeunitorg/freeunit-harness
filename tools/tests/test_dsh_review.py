"""Tests of tools/dsh-review. Fake dsh and bwrap; no model, no network.

Run: python3 -m unittest discover -s tools/tests -v
"""
import http.server, json, os, shutil, subprocess, sys, tempfile, threading, unittest, urllib.error, urllib.request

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
                               "--peak", *(() if "--host" in args or "--continue" in args else ("--host", "deepseek")),
                               *args, self.head], env=self.env, capture_output=True, text=True, timeout=60)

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

    def test_siliconflow_is_the_default_and_needs_a_key(self):
        self.env.pop("OPENROUTER_API_KEY", None)
        args = [TOOL, "--repo", self.path("repo"), "--base", self.base, "--out", self.path("out")]
        r = subprocess.run([*args, self.head], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2)
        self.assertIn("OPENROUTER_API_KEY", r.stderr)
        r = subprocess.run([*args, "--dry", self.head], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertIn("pack, siliconflow, cap", r.stdout)

    def test_continue(self):
        self.write("bin/dsh", "#!/usr/bin/env python3\nimport json, sys\nsys.stdin.read()\n"
                   "print(json.dumps({'type': 'session', 'sessionId': 'session-1'}))\n"
                   "print(json.dumps({'type': 'status', 'phase': 'step_end', 'usage': {'inputTokens': 1, 'outputTokens': 1}}))\n"
                   "print(json.dumps({'type': 'final', 'text': ' '.join(sys.argv), 'reason': {'kind': 'completed'}}))\n")
        self.env["OPENROUTER_API_KEY"] = "secret-key"
        self.git("update-ref", "refs/remotes/origin/master", self.base)
        first = self.head
        self.assertEqual(self.run_tool("--host", "siliconflow").returncode, 0)
        for n in range(1, 7):
            # An amended commit, as after a fix.
            self.git("reset", "-q", "--hard", self.base)
            self.head = self.commit("int\nnxt_one(void)\n{\n    return %d;\n}\n" % (n + 5))
            r = subprocess.run([TOOL, "--repo", self.path("repo"), "--out", self.path(f"out{n}"), "--continue",
                                self.path("out" + (str(n - 1) if n > 1 else "")), self.head],
                               env=self.env, capture_output=True, text=True, timeout=60)
            if n == 6:
                self.assertEqual(r.returncode, 2)
                self.assertIn("start a new session", r.stderr)
                break
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(self.path(f"out{n}/result.json")) as f:
                result = json.load(f)
            self.assertEqual((result["round"], result["base"], result["host"]), (n, first, "siliconflow"))
            with open(self.path(f"out{n}/report.md")) as f:
                report = f.read()
            self.assertIn(f"siliconflow, repeat {n}\n", report)
            self.assertIn("--session-id session-1", report)
            first = self.head
        for folder, _, names in os.walk(self.tmp):
            for name in names:
                with open(os.path.join(folder, name), errors="replace") as f:
                    self.assertNotIn("secret-key", f.read())

    def test_continue_asks_a_stopped_run_for_its_report(self):
        self.git("update-ref", "refs/remotes/origin/master", self.base)
        self.write("bin/dsh", "#!/usr/bin/env python3\nimport json, sys\nsys.stdin.read()\n"
                   "print(json.dumps({'type': 'session', 'sessionId': 'session-1'}))\n"
                   "print(json.dumps({'type': 'status', 'phase': 'step_end', 'usage': {'inputTokens': 1, 'outputTokens': 1}}))\n"
                   "if '--session-id' in sys.argv:\n"
                   "    print(json.dumps({'type': 'final', 'text': 'late', 'reason': {'kind': 'completed'}}))\n")
        self.assertEqual(self.run_tool().returncode, 1)
        for folder, code in ("out1", 0), ("out2", 2):
            r = subprocess.run([TOOL, "--repo", self.path("repo"), "--peak", "--out", self.path(folder), "--continue",
                                self.path("out" if folder == "out1" else "out1"), self.head],
                               env=self.env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, code, r.stderr)
        self.assertIn("already reviewed", r.stderr)
        with open(self.path("out1/result.json")) as f:
            result = json.load(f)
        self.assertEqual((result["round"], result["base"]), (0, self.base))
        with open(self.path("out1/prompt.txt")) as f:
            self.assertIn("Write the report now", f.read())

    def test_continue_refuses_another_base(self):
        self.write("out/result.json", json.dumps({"round": 0, "head": self.head, "host": "deepseek", "mode": "pack", "end": "completed"}))
        self.write("out/events.jsonl", '{"type":"session","sessionId":"s"}\n')
        os.makedirs(self.path("out/dsh-home"))
        self.git("update-ref", "refs/remotes/origin/master", self.head)
        self.git("checkout", "-q", "-b", "b")
        old, self.head = self.head, self.commit("int\nnxt_one(void)\n{\n    return 9;\n}\n")
        self.git("checkout", "-q", "-b", "c", self.base)
        self.write("out/result.json", json.dumps({"round": 0, "head": self.commit("x\n"), "host": "deepseek", "mode": "pack", "end": "completed"}))
        r = subprocess.run([TOOL, "--repo", self.path("repo"), "--out", self.path("out1"), "--dry", "--continue",
                            self.path("out"), self.head], env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2)
        self.assertIn("another base", r.stderr)

    def test_the_same_folder_is_not_used_twice(self):
        self.assertEqual(self.run_tool("--dry").returncode, 0)
        r = self.run_tool("--cap", "1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("exists", r.stderr)


class Pin(unittest.TestCase):
    """openrouter_pin.py against a fake OpenRouter."""

    def setUp(self):
        seen = self.seen = []
        lines = self.lines = []

        class Fake(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append((body, self.headers["Authorization"]))
                self.send_response(200)
                self.end_headers()
                for line in lines:
                    self.wfile.write(line)

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        sys.path.insert(0, os.path.dirname(TOOL))
        self.addCleanup(sys.path.remove, os.path.dirname(TOOL))
        import openrouter_pin
        self.pin = openrouter_pin.Pin("host/fp8", "key", 0.05, f"http://127.0.0.1:{server.server_port}/")
        self.addCleanup(self.pin.close)

    def ask(self, url=None):
        request = urllib.request.Request((url or self.pin.base_url) + "/chat/completions", b'{"provider": {"only": ["x"]}}')
        try:
            with urllib.request.urlopen(request, timeout=10) as a:
                return a.status, a.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, b""

    def test_host_price_and_cap(self):
        self.lines[:] = [b'data: {"provider": "Host", "choices": []}\n\n', b": note\n\n",
                         b'data: {"provider": "Host", "usage": {"cost": 0.03}}\n\n', b"data: [DONE]\n\n"]
        self.assertEqual(self.ask(), (200, b"".join(self.lines)))
        body, login = self.seen[0]
        self.assertEqual(body["provider"], {"only": ["host/fp8"], "allow_fallbacks": False})
        self.assertEqual(login, "Bearer key")
        self.assertEqual(self.ask()[0], 200)
        self.assertAlmostEqual(self.pin.cost, 0.06)
        self.assertEqual(self.pin.providers, {"Host"})
        self.assertEqual(self.ask()[0], 402)
        self.assertEqual(len(self.seen), 2)

    def test_an_answer_without_a_price_ends_it(self):
        self.lines[:] = [b"data: [DONE]\n\n"]
        self.assertEqual(self.ask()[0], 200)
        self.assertTrue(self.pin.unknown)
        self.assertEqual(self.ask()[0], 402)

    def test_the_path_is_secret(self):
        self.assertEqual(self.ask(self.pin.base_url.rsplit("/", 1)[0])[0], 404)
        self.assertEqual(self.seen, [])


if __name__ == "__main__":
    unittest.main()
