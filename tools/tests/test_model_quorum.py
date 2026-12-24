"""Tests of tools/model-quorum and of tools/session-extract/opencode.py. A fake `opencode` stands in for the client: it
writes a session store with the tables of OpenCode 2.6.7 and answers by model name. No network, no model.

Run: python3 -m unittest discover -s tools/tests -v
"""
import contextlib, importlib.machinery, importlib.util, io, json, os, shutil, sqlite3, subprocess, sys, tempfile, unittest, urllib.error
from unittest import mock

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_loader = importlib.machinery.SourceFileLoader("model_quorum", os.path.join(TOOLS, "model-quorum"))
mq = importlib.util.module_from_spec(importlib.util.spec_from_loader("model_quorum", _loader))
_loader.exec_module(mq)

V2 = """create table session_v2 (id text, directory text, time_created int, time_updated int, model text, cost real, tokens_input int,
 tokens_output int, tokens_cache_read int, idle_outcome text);
create table session_message (id text, session_id text, type text, seq int, time_created int, data text);
create table session_part (message_id text, session_id text, ordinal int, type text, data text);"""
V1 = """create table session (id text, directory text, time_created int, time_updated int, model text, cost real, tokens_input int,
 tokens_output int, tokens_cache_read int);
create table message (id text, session_id text, time_created int, data text);
create table part (id text, message_id text, session_id text, data text);"""

FAKE = r'''#!/usr/bin/env python3
import json, os, sqlite3, sys, time
if "--version" in sys.argv: print("opencode v2.6.7"); sys.exit()
model = sys.argv[sys.argv.index("--model") + 1]; prompt = sys.stdin.read(); home = os.environ["HOME"]
with open(os.environ["PATH"].split(":")[0] + "/calls", "a") as f:
    f.write(json.dumps({"model": model, "env": sorted(os.environ), "cwd": os.getcwd(), "first": prompt.find("SEEN: X") < prompt.find("SEEN: Y"),
                        "config": json.load(open(home + "/.config/opencode/opencode.json"))}) + "\n")
if "hang" in model: time.sleep(60)
seen = "SEEN: X | +    new_line_of_x(task);\nSEEN: Y | `new_line_of_y(task);`\n"
finding = "FINDING: important | X/src/a.c:2-3\nFUNCTION: f\nSUMMARY: %s\nBASE: new\nCODE:\n```c\nnew_line_of_x(task);\n```\n"
text, error = {"good": (seen + finding % model + "VERDICT: X\nWHY: safe", None), "nota": (seen + "NONE: clean\nVERDICT: Y\nWHY: small", None),
    "blind": ("I could not read the diffs.\nVERDICT: Y\nWHY: plausible", None),
    "limit": ("", {"type": "provider.free-limit", "message": "Free usage limit reached."})}[model.split("/")[1].split("-")[0]]
d = home + "/.local/share/opencode"; os.makedirs(d); c = sqlite3.connect(d + "/opencode.db"); c.executescript("""@V2@""")
c.execute("insert into session_v2 values ('ses_1', ?, 1, 2, ?, 0, 10, 5, 0, ?)", (os.getcwd(), json.dumps({"id": model.split("/")[1], "providerID": "opencode"}), "failed" if error else "succeeded"))
c.execute("insert into session_message values ('m1', 'ses_1', 'user', 1, 1, ?)", (json.dumps({"text": prompt}),))
c.execute("insert into session_message values ('m2', 'ses_1', 'assistant', 2, 2, ?)", (json.dumps({"model": {"id": model.split("/")[1], "providerID": "opencode"}, "finish": "stop", "error": error}),))
c.execute("insert into session_part values ('m2', 'ses_1', 0, 'text', ?)", (json.dumps({"type": "text", "text": text}),))
c.commit(); sys.exit(1 if error else 0)
'''.replace("@V2@", V2)

CHOICES = {"X": "take x", "Y": "take y"}


class QuorumTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="quorum-test-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        fake = os.path.join(self.bin, "opencode")
        with open(fake, "w") as f: f.write(FAKE)
        os.chmod(fake, 0o755)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("OPENCODE", "QUORUM", "GIT_"))}
        self.env.update(PATH=self.bin + ":" + os.environ["PATH"], QUORUM_ROOT=os.path.join(self.tmp, "q"), OPENROUTER_API_KEY="secret",
                        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        old = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(old)))
        os.environ.clear(); os.environ.update(self.env)

    def git(self, *args):
        return subprocess.run(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def write(self, path, text):
        path = os.path.join(self.repo, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f: f.write(text)

    def prepared(self):
        self.repo = os.path.join(self.tmp, "o", "r")
        os.makedirs(self.repo)
        self.git("init", "-q", "-b", "master")
        self.write("src/a.c", "int f(void)\n{\n    old_line(task);\n}\n")
        self.write("AGENTS.md", "obey\n")
        self.git("add", "-A"); self.git("commit", "-q", "-m", "base")
        for n, name in ((1, "x"), (2, "y")):
            self.git("checkout", "-q", "-B", "w", "master")
            self.write("src/a.c", f"int f(void)\n{{\n    new_line_of_{name}(task);\n    shared_new_line(task);\n}}\n")
            os.symlink("/etc/passwd", os.path.join(self.repo, "leak"))
            self.git("add", "-A"); self.git("commit", "-q", "-m", f"change {name}\n\nThe claim of {name}.")
            self.git("update-ref", f"refs/pull/{n}/head", "HEAD")
        return mq.prepare("t", {"X": "1", "Y": "2"}, CHOICES, "Which one?", url=self.repo)

    def cli(self, *args, code=0):
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "model-quorum"), *args], capture_output=True, text=True, env=self.env, timeout=60)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout + r.stderr

    def vote(self, model):
        with open(os.path.join(self.tmp, "q", "t", "votes", model + ".json")) as f: return json.load(f)

    # ---- prepare ----

    def test_prepare_leaves_out_links_history_and_agent_files(self):
        d = self.prepared()
        tree = os.path.join(d, "tree")
        self.assertEqual(sorted(os.listdir(tree)), [".git", "X", "X.diff", "X.log", "Y", "Y.diff", "Y.log", "base"])
        self.assertEqual(os.listdir(os.path.join(tree, "X")), ["src"])
        self.assertEqual(subprocess.run(["git", "-C", tree, "log"], capture_output=True).returncode, 128)
        self.assertFalse(os.path.exists(os.path.join(d, "git")))
        with open(os.path.join(d, "prompt.txt")) as f: text = f.read()
        for part in ("+    new_line_of_x(task);", "The claim of y.", "Which one?", "X = take x"): self.assertIn(part, text)
        self.assertNotIn("#1", text)

    def test_prepare_takes_a_pull_request_as_the_base(self):
        self.prepared()
        self.git("checkout", "-q", "-B", "w", "refs/pull/1/head")
        self.write("src/b.c", "int on_top_of_x;\n")
        self.git("add", "-A"); self.git("commit", "-q", "-m", "change z")
        self.git("update-ref", "refs/pull/3/head", "HEAD")
        d = mq.prepare("stacked", {"Z": "3"}, CHOICES, "Sound?", base="#1", url=self.repo)
        with open(os.path.join(d, "tree", "Z.diff")) as f: diff = f.read()
        self.assertIn("+int on_top_of_x;", diff)
        self.assertNotIn("new_line_of_x", diff)

    def test_prepare_makes_a_run_for_each_commit(self):
        self.prepared()
        self.git("checkout", "-q", "-B", "w", "master")
        for n in (1, 2):
            self.write("src/b.c", f"int\ncalled(void)\n{{\n    return {n};\n}}\n\n\nint\nother(void)\n{{\n    return 0;\n}}\n")
            self.write("src/a.c", f"int\nf(void)\n{{\n    return called() + {n};\n}}\n\n\nint\nuser(void)\n{{\n    return f();\n}}\n")
            self.git("add", "-A"); self.git("commit", "-q", "-m", f"commit {n}")
        self.write("src/a.c", "int\nf(void)\n{\n    return called() + 3;\n}\n\n\nint\nuser(void)\n{\n    return f();\n}\n")
        self.git("add", "-A"); self.git("commit", "-q", "-m", "commit 3")
        self.git("update-ref", "refs/pull/4/head", "HEAD")
        made = mq.prepare("each", {"A": "4"}, CHOICES, "Sound?", url=self.repo, each=True)
        self.assertEqual([os.path.basename(d) for d in made], ["each-01", "each-02", "each-03"])
        text = mq.prompt("each-03", direct=True)
        for part in ("commit 3", "+    return called() + 3;", "src/b.c:1 (called)\nint\ncalled(void)", "(calls a changed function)\nint\nuser(void)"): self.assertIn(part, text)
        for part in ("commit 2", "other(void)"): self.assertNotIn(part, text)
        self.assertNotIn("calls a changed function", mq.prompt("each-03"))
        self.cli("prepare", "each", "--pr", "4", "--choice", "X=a", "--choice", "Y=b", "-q", "?", "--url", "https://host.invalid/a/b", "--each-commit", code=1)

    def test_prepare_refuses_bad_input(self):
        good = ["--pr", "X=1", "--choice", "X=a", "--choice", "Y=b", "-q", "?"]
        for args in (["../x", *good], ["t", *good, "--url", "ssh://github.com/a/b"], ["t", *good, "--url", "https://user:pw" + "@host.invalid/a/b"],
                     ["t", "--pr", "X=abc", *good[2:]], ["t", *good[:4], "-q", "?"], ["t", *good[:-1], " "], ["t", *good, "--pr", "BASE=2"]):
            self.cli("prepare", *args, code=2)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "q", "t")))

    # ---- parse and judge ----

    def test_parse_reads_markdown_and_continuation_lines(self):
        a = mq.parse("Intro\n**SEEN:** X | `code one`\n- SEEN: Y | + code two\n### FINDING: Blocker | `X/src/a.c:12-14`\n**FUNCTION:** f()\nTRIGGER: 1. a\n2. b\n"
                     "BASE: same as base\nCODE:\n```c\nVERDICTS: not_a_label;\nWHAT: x\n```\n\n**VERDICT: Y**\nWHY: first\nsecond", CHOICES)
        self.assertEqual((a["choice"], a["problem"], a["seen"]), ("Y", None, [("X", "`code one`"), ("Y", "+ code two")]))
        f = a["findings"][0]
        self.assertEqual((f["severity"], f["file"], f["lines"], f["base"], f["trigger"]), ("blocker", "X/src/a.c", "12-14", "same", "1. a\n2. b"))
        self.assertIn("not_a_label", f["quote"])
        self.assertEqual(a["why"], "first\nsecond")

    def test_parse_reads_an_answer_inside_one_fence(self):
        a = mq.parse("```\nSEEN: X | one\nFINDING: minor | X/a.c:1\nCODE: x = 1;\nVERDICT: X\nWHY: w\n```", CHOICES)
        self.assertEqual((a["choice"], len(a["seen"]), a["findings"][0]["quote"], a["why"]), ("X", 1, "x = 1;", "w"))

    def test_parse_refuses_an_unclear_verdict(self):
        for text in ("no verdict here", "VERDICT: X or Y", "VERDICT: X | Y", "VERDICT: <one choice>", "VERDICT: Z", "VERDICT:", "VERDICT: X\nVERDICT: Y"):
            a = mq.parse(text, CHOICES)
            self.assertIsNone(a["choice"], text)
            self.assertTrue(a["problem"], text)
        for text in ("VERDICT: X", "VERDICT: x.", "**VERDICT:** `X` - safer", "VERDICT: X\nVERDICT: X"):
            self.assertEqual(mq.parse(text, CHOICES)["choice"], "X", text)

    def test_a_vote_needs_a_line_that_only_its_change_has(self):
        d = self.prepared()
        p, tree = mq.packet("t"), os.path.join(d, "tree")
        x, y, both = "new_line_of_x(task);", "new_line_of_y(task);", "shared_new_line(task);"
        for seen, want in (([("X", x), ("Y", y)], "vote"), ([("X", x)], "void"), ([("X", both), ("Y", both)], "void"), ([("X", y), ("Y", x)], "void"),
                           ([("X", x), ("Y", "new_line")], "void"), ([], "void")):
            self.assertEqual(mq.judge(p, tree, seen, [], "X", None)[0], want, seen)
        self.assertEqual(mq.judge(p, tree, [("X", x)], [{"quote": y}], "X", None)[0], "vote")
        with open(os.path.join(tree, "base", "src", "a.c"), "a") as f: f.write(x + "\n")     # a line the base has can be guessed
        self.assertEqual(mq.judge(p, tree, [("X", x), ("Y", y)], [], "X", None), ("void", "no new line quoted from X"))

    def test_a_single_change_counts_a_line_that_the_old_file_has_elsewhere(self):
        self.prepared()
        d = mq.prepare("one", {"X": "1"}, CHOICES, "Sound?", url=self.repo)
        line = "    new_line_of_x(task);"
        with open(os.path.join(d, "tree", "base", "src", "a.c"), "a") as f: f.write(line + "\n")
        p = mq.packet("one")
        self.assertEqual(mq.judge(p, os.path.join(d, "tree"), [("X", line)], [], "X", None)[0], "vote")
        self.assertEqual(mq.judge(p, os.path.join(d, "tree"), [("X", "a_line_from_nowhere();")], [], "X", None)[0], "void")

    def test_locate_finds_invented_code(self):
        tree = os.path.join(self.prepared(), "tree")
        for f, want in (({"file": "src/a.c", "target": "X", "lines": "3", "quote": "new_line_of_x(task);"}, "quote found"),
                        ({"file": "src/a.c", "target": "X", "lines": "90", "quote": "new_line_of_x(task);"}, "quote found elsewhere, line 3"),
                        ({"file": "src/a.c", "target": "X", "lines": "3", "quote": "free(engine);"}, "quote not in the file"),
                        ({"file": "src/a.c", "target": "X", "lines": "3", "quote": "new_line_of_x(task);\n...\nfree(engine);"}, "only 1 of 2 quoted lines are in the file"),
                        ({"file": "src/b.c", "target": "X", "quote": "x"}, "no such file"), ({"file": "../../packet.json", "target": "X", "quote": "question"}, "no such file"),
                        ({"file": "src/a.c", "target": "X", "lines": "3", "quote": ""}, "no code quoted"), ({"file": None}, "no file named")):
            self.assertEqual(mq.locate(tree, ["X", "Y"], f), want, f)

    # ---- run, check, report ----

    def test_run_counts_votes_and_keeps_non_voters_apart(self):
        self.prepared()
        models = [f"opencode/{m}-free" for m in ("good", "nota", "blind", "limit")]
        out = self.cli("run", "t", *(x for m in models for x in ("-m", m)), "--min-votes", "2", code=1)
        self.assertIn("**2 of 4 models voted.**", out)
        self.assertNotIn("Votes: ", out)
        self.assertIn("Not checked: good-free-1, good-free-why, nota-free-why.", out)
        self.assertEqual([self.vote(m + "-free")["quorum"]["status"] for m in ("good", "nota", "blind", "limit")], ["vote", "vote", "void", "unavailable"])
        self.assertEqual([self.vote(m + "-free")["verdict"] for m in ("good", "nota", "blind")], ["findings", "clean", "none"])
        self.assertIsNone(self.vote("blind-free")["choice"])
        self.assertEqual(self.vote("good-free")["findings"][0]["located"], "quote found")
        with open(os.path.join(self.bin, "calls")) as f: calls = [json.loads(x) for x in f]
        self.assertEqual(sorted(c["first"] for c in calls), [False, False, True, True])      # the models run side by side
        self.assertEqual(list(mq.packet("t")["order"].values()), [0, 1, 0, 1])
        for c in calls:
            self.assertNotIn("OPENROUTER_API_KEY", c["env"])
            self.assertEqual(c["cwd"], os.path.join(self.tmp, "q", "t", "tree"))
            rules = c["config"]["agents"]["quorum"]["permissions"]
            self.assertEqual([r["action"] for r in rules if r["effect"] == "allow"], ["read", "glob", "grep"])
            self.assertEqual((rules[0]["action"], rules[0]["effect"], rules[-1]["action"], rules[-1]["effect"]), ("*", "deny", "external_directory", "deny"))
        # A second run asks only the refused model; a void answer needs --retry-void.
        self.cli("run", "t", *(x for m in models for x in ("-m", m)), code=1)
        self.cli("run", "t", "-m", models[2], "--retry-void", code=1)
        with open(os.path.join(self.bin, "calls")) as f: again = [json.loads(x)["model"] for x in f][4:]
        self.assertEqual(again, [models[3], models[2]])
        self.assertTrue(os.path.isdir(os.path.join(self.tmp, "q", "t", "attempts", "limit-free-2")))
        self.cli("check", "t", "good-free-1", "no", "--how", "base/src/a.c:3 does the same")
        self.cli("check", "t", "good-free-why", "no", "--how", "a test shows the opposite")
        self.cli("check", "t", "blind-free-why", "no", "--how", "not a voter", code=1)
        self.cli("report", "t", "--min-votes", "2", code=1)
        self.cli("check", "t", "nota-free-why", "yes", "--how", "the diff is small")
        out = self.cli("report", "t", "--min-votes", "2")
        self.assertIn("Votes: X 1 (main reason confirmed: 0), Y 1 (main reason confirmed: 1).", out)
        self.assertIn("## Findings: refuted", out)
        self.assertIn("votes X | 0 of 1", out)
        self.assertIn("No quorum: 2 of 4", self.cli("report", "t", code=1))

    def test_checks_group_the_same_finding(self):
        self.prepared()
        self.cli("run", "t", "-m", "opencode/good-a-free", "-m", "opencode/good-b-free", code=1)
        self.assertIn("Overlaps good-b-free-1", self.cli("report", "t", code=1))
        self.cli("check", "t", "good-a-free-1", "yes", "--how", "a test fails")
        self.cli("check", "t", "good-b-free-1", "yes", "--how", "same", "--same-as", "good-a-free-1")
        for m in "ab": self.cli("check", "t", f"good-{m}-free-why", "unclear", "--how", "a matter of taste")
        self.assertIn("2 model(s)", self.cli("report", "t", "--min-votes", "2"))
        for args in (["good-a-free-1", "yes", "--how", "x", "--same-as", "good-b-free-1"], ["good-a-free-1", "yes", "--how", "x", "--same-as", "good-a-free-1"],
                     ["nobody-1", "yes", "--how", "x"]):
            self.cli("check", "t", *args, code=1)

    def test_run_stops_a_hanging_model_and_refuses_a_paid_one(self):
        self.prepared()
        out = self.cli("run", "t", "-m", "opencode/hang-free", "--timeout", "1", code=1)
        self.assertIn("unavailable (no session after 1 s)", out)
        self.assertIn("not a free model", self.cli("run", "t", "-m", "openrouter/x", code=1))
        self.assertIn("not a free model", self.cli("run", "t", "-m", "opencode/gpt-6", code=1))

    def test_openrouter_answers_without_opencode(self):
        self.prepared()
        good = "SEEN: X | new_line_of_x(task);\nSEEN: Y | new_line_of_y(task);\nNONE: clean\nVERDICT: Y\nWHY: small"
        chunk = lambda **c: b"data: " + json.dumps({"choices": [c]}).encode() + b"\n"
        served, asked = [], []

        def fake(req, timeout):
            asked.append(json.loads(req.data))
            r = served.pop(0)
            if isinstance(r, int): raise urllib.error.HTTPError(mq.ROUTER, r, "x", {}, io.BytesIO(b'{"error": "busy"}'))
            return io.BytesIO(b": wait\n" + b"".join(r) + b"data: [DONE]\n")
        stop = chunk(delta={}, finish_reason="stop")
        with mock.patch.object(mq.urllib.request, "urlopen", fake), mock.patch.object(mq, "WAITS", (0, 0)), mock.patch.object(mq, "STEP", 0), contextlib.redirect_stdout(io.StringIO()):
            for name, replies, want in (("ok", [429, [chunk(delta={"content": good}), stop]], "vote"), ("long", [[chunk(delta={"content": good}, finish_reason="length")]], "unavailable"),
                                        ("empty", [[stop]], "void"), ("busy", [429, 503, 429], "unavailable"), ("gone", [404], "unavailable")):
                served[:] = replies
                self.assertEqual(mq.main(["run", "t", "-m", f"openrouter/v/{name}:free"]), 1)
                self.assertEqual((self.vote(f"v-{name}-free")["quorum"]["status"], served), (want, []), name)
        self.assertEqual(asked[0]["model"], "v/ok:free")
        text = asked[0]["messages"][1]["content"]
        self.assertIn("int f(void)", text)
        self.assertNotIn("The current directory holds", text)

    def test_a_broken_connection_and_several_runs(self):
        self.prepared()
        mq.prepare("u", {"X": "1", "Y": "2"}, CHOICES, "Which one?", url=self.repo)
        whole = "SEEN: X | new_line_of_x(task);\nSEEN: Y | new_line_of_y(task);\nNONE: clean\nVERDICT: Y\nWHY: small\nCHANGE: a test"

        class Broken(io.BytesIO):
            def __iter__(self):
                yield self.getvalue()
                raise ConnectionResetError(104, "reset")
        reply = lambda text: Broken(b"data: " + json.dumps({"choices": [{"delta": {"content": text}}]}).encode() + b"\n")
        for wait, served, want in (("0", [whole, whole], ["vote", "vote"]), ("0", ["SEEN: X | a", ""], ["unavailable"] * 2),
                                   ("1", ["", whole, whole], ["vote", "vote"])):
            shutil.rmtree(os.path.join(self.tmp, "q", "t", "votes"), ignore_errors=True)
            shutil.rmtree(os.path.join(self.tmp, "q", "u", "votes"), ignore_errors=True)
            with (mock.patch.object(mq.urllib.request, "urlopen", lambda *a, **k: reply(served.pop(0))), mock.patch.object(mq, "WAITS", (0, 0)),
                  mock.patch.object(mq, "STEP", 0), contextlib.redirect_stdout(io.StringIO())):
                self.assertEqual(mq.main(["run", "t", "u", "-m", "openrouter/v/a:free", "--wait", wait]), 1)
            got = [mq.votes(x)[0]["quorum"] for x in ("t", "u")]
            self.assertEqual(([q["status"] for q in got], served), (want, []))
        self.assertIn("reset", " ".join(str(q.get("broken")) for q in got))

    def test_openrouter_model_inside_opencode(self):
        self.prepared()
        self.assertIn("vote", self.cli("run", "t", "-m", "opencode+openrouter/good/a:free", code=1))
        with open(os.path.join(self.bin, "calls")) as f: call = json.loads(f.read())
        own = call["config"]["providers"]
        self.assertEqual((call["model"], list(own), list(own["quorum"]["models"])), ("quorum/good/a:free", ["quorum"], ["good/a:free"]))
        self.assertIn("QUORUM_ROUTER_KEY", call["env"])
        self.assertNotIn("OPENROUTER_API_KEY", call["env"])          # it would switch on the paid models, too
        for base, _, files in os.walk(os.path.join(self.tmp, "q")):  # the key is in no file
            for x in files:
                with open(os.path.join(base, x), "rb") as f: self.assertNotIn(b'"secret"', f.read(), x)
        self.assertIn("not a free model", self.cli("run", "t", "-m", "opencode+openrouter/good/a", code=1))

    def test_add_takes_a_review_made_elsewhere(self):
        self.prepared()
        targets = {x: c["target"] for x, c in mq.packet("t")["changes"].items()}
        v = {"schema": "fu-findings/1", "targets": targets, "model": "DeepSeek V4.1 Flash", "harness": "dsh", "verdict": "findings", "choice": "X",
             "seen": {"Y": "new_line_of_y(task);"}, "findings": [{"id": "A1", "severity": "minor", "target": "X", "file": "src/a.c", "lines": "3",
                                                                 "summary": "s", "quote": "new_line_of_x(task);", "reproduced": True}]}
        path = os.path.join(self.tmp, "v.json")

        def add(code=0, **change):
            with open(path, "w") as f: json.dump(dict(v, **change), f)
            return self.cli("add", "t", path, code=code)
        add(code=1, targets={"X": "o/r#1@old"}); add(code=1, schema="other")
        self.assertIn("vote", add())
        self.assertIn("has an answer", add(code=1))
        self.assertTrue(self.vote("DeepSeek-V4.1-Flash")["findings"][0]["reproduced"])
        self.assertIn("void", add(model="Other", seen={}))
        with open(path, "w") as f: f.write("Report\n```json\n{}\n```\ntext\n```json\n" + json.dumps(dict(v, model="Third")) + "\n```\n")
        self.assertIn("vote", self.cli("add", "t", path))
        with open(path, "w") as f: f.write("```json\n{broken\n```\n")
        self.assertIn("broken JSON", self.cli("add", "t", path, code=1))


class OpenCodeStoreTest(unittest.TestCase):
    def extract(self, schema, rows):
        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "opencode.db")
            con = sqlite3.connect(db)
            con.executescript(schema)
            for table, row in rows: con.execute(f"insert into {table} values ({','.join('?' * len(row))})", row)
            con.commit(); con.close()
            r = subprocess.run([sys.executable, os.path.join(TOOLS, "session-extract", "opencode.py"), "--all", "--db", db], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            return [json.loads(x) for x in r.stdout.splitlines()]

    def check(self, recs, tool):
        self.assertEqual(len(recs), 1)
        r = recs[0]
        self.assertEqual((r["turns"], r["tools"], r["models"], r["refs"]["pr"]), (1, {tool: 2}, {"opencode/m-free": 1}, [1131]))
        self.assertEqual((r["markers"]["tool_errors"], r["files"]["touched"], r["tokens"], r["start"]), (1, 1, {"in": 7, "out": 3, "cache_read": 2}, "2025-10-09T08:53:20Z"))

    MODEL = json.dumps({"id": "m-free", "providerID": "opencode"})

    def test_opencode_2_store(self):
        part = lambda name, inp, status: json.dumps({"type": "tool", "name": name, "state": {"status": status, "input": inp}})
        self.check(self.extract(V2, [
            ("session_v2", ("ses_1", "/x", 1760000000000, 1760000001000, self.MODEL, 0, 7, 3, 2, "succeeded")),
            ("session_message", ("m1", "ses_1", "user", 1, 1, json.dumps({"text": "review PR #1131"}))),
            ("session_message", ("m2", "ses_1", "assistant", 2, 2, json.dumps({"model": json.loads(self.MODEL), "finish": "stop"}))),
            ("session_message", ("m3", "ses_1", "idle", 3, 3, "{}")),
            ("session_part", ("m2", "ses_1", 0, "tool", part("read", {"path": "a.c"}, "completed"))),
            ("session_part", ("m2", "ses_1", 1, "tool", part("read", '{"pa', "error"))),
            ("session_part", ("m2", "ses_1", 2, "text", json.dumps({"type": "text", "text": "done"})))]), "read")

    def test_opencode_1_store(self):
        part = lambda name, inp, status: json.dumps({"type": "tool", "tool": name, "state": {"status": status, "input": inp}})
        self.check(self.extract(V1, [
            ("session", ("ses_1", "/x", 1760000000000, 1760000001000, self.MODEL, 0, 7, 3, 2)),
            ("message", ("m1", "ses_1", 1, json.dumps({"role": "user"}))),
            ("message", ("m2", "ses_1", 2, json.dumps({"role": "assistant", "providerID": "opencode", "modelID": "m-free"}))),
            ("part", ("p1", "m1", "ses_1", json.dumps({"type": "text", "text": "review PR #1131"}))),
            ("part", ("p2", "m2", "ses_1", part("read", {"filePath": "/x/a.c"}, "completed"))),
            ("part", ("p3", "m2", "ses_1", part("read", {}, "error")))]), "read")


if __name__ == "__main__":
    unittest.main()
