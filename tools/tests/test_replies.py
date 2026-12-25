"""Tests of tools/replies. A fake gh answers from files; nothing touches the network.

Run: python3 -m unittest discover -s tools/tests -v
"""
import base64, json, os, shutil, subprocess, sys, tempfile, unittest
from test_signals import GH, TOOLS

HEAD, OLD, R = "a1" * 20, "b2" * 20, "repos/freeunitorg/freeunit"
SINCE = "2026-12-24T12:00:00Z"
FORM = f"""Review of {HEAD[:8]}, freeunit#7
Blockers: 0, important: 1, minor: 0
[important] src/x.c:2 the result is dropped
quote: if (ret != NXT_OK) {{
proof: step 1, step 2
Checked: src/x.c
Not checked: macOS
Reviewed-by: Muse Spark 1.3 (app 1)
"""


class Replies(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="replies-test-")); self.addCleanup(shutil.rmtree, self.tmp)
        with open(self.path("gh"), "w") as f: f.write(GH)
        os.chmod(self.path("gh"), 0o755)
        self.comments, self.inline, self.reviews = [], [], []
        self.env = dict(os.environ, SIGNALS_GH=self.path("gh"), FAKE_GH=self.path("gh.json"), SIGNALS_NOW="2026-12-25T12:00:00Z", REPLIES_STATE=self.path("state.json"))

    def path(self, name): return os.path.join(self.tmp, name)

    def add(self, body, to=None, **more):
        to = self.comments if to is None else to
        c = {"id": len(to) + 1, "body": body, "user": {"login": "andypost"}, "author_association": "MEMBER", "html_url": f"u{len(to) + 1}",
             "issue_url": R + "/issues/7", "pull_request_url": R + "/pulls/7", "updated_at": "2026-12-25T11:50:00Z"}
        to.append(dict(c, **more))

    def run_it(self, *args, code=0, since=SINCE, drop=()):
        pull = {"number": 7, "state": "open", "updated_at": "2026-12-25T11:59:00Z", "head": {"sha": HEAD}}
        text = "int x;\n    if (ret != NXT_OK) {\n"
        answers = {f"{R}/pulls?state=open": [pull], f"{R}/issues/comments?since={since}": self.comments, f"{R}/pulls/comments?since={since}": self.inline,
                   f"{R}/pulls/7/reviews": self.reviews, f"{R}/contents/src/x.c?ref={HEAD}": {"content": base64.b64encode(text.encode()).decode()},
                   f"{R}/commits/{HEAD}": {"commit": {"committer": {"date": "2026-12-25T11:55:00Z"}}}}
        for path in drop: answers[path] = "broken"
        with open(self.path("gh.json"), "w") as f: json.dump(answers, f)
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "replies"), *args], capture_output=True, text=True, env=self.env, timeout=30)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout

    def letters(self, text):
        with open(self.path("desk"), "w") as f: f.write(text)
        return self.path("desk")

    def test_form(self):
        self.add(FORM)
        out = self.run_it("--json", self.path("out.json"))
        for part in ("Muse, 10 min, current head, B0 I1 m0", "[important] src/x.c:2 (quote found)", "| the result is dropped", "not checked: | macOS", "to check: 1 findings"):
            self.assertIn(part, out)
        with open(self.path("out.json")) as f: got = json.load(f)[0]
        self.assertEqual((got["schema"], got["targets"], got["model"], got["harness"], got["verdict"]),
                         ("fu-findings/1", {"A": f"freeunitorg/freeunit#7@{HEAD}"}, "Muse Spark 1.3", "app 1", "findings"))
        self.assertEqual(got["findings"][0]["quote"], "if (ret != NXT_OK) {")

    def test_quote_is_the_anchor(self):
        self.add(FORM.replace("x.c:2", "x.c:90"))
        self.add(FORM.replace("ret != NXT_OK", "never == written").replace("Muse Spark 1.3", "Codex"))
        out = self.run_it()
        self.assertIn("quote found at line 2", out)
        self.assertIn("QUOTE NOT IN THE FILE", out)

    def test_same_place(self):
        self.add(FORM); self.add(FORM.replace("Muse Spark 1.3", "Codex"), updated_at="2026-12-25T11:51:00Z")
        self.assertIn("same place as Muse", self.run_it())

    def test_old_head(self):
        self.add(FORM.replace(HEAD[:8], OLD[:8])); self.add("Blockers: 0, important: 0, minor: 0\nReviewed-by: Grok")
        out = self.run_it()
        self.assertIn("OLD HEAD " + OLD[:8], out)
        self.assertIn("Grok, 10 min, OLDER THAN THE HEAD", out)
        self.assertIn("does not say what was checked", out)

    def test_known_false_only_for_a_listed_model(self):
        for model, known in (("Claude Opus 5.6", 1), ("Claude Opus 99", 0)):
            self.comments = []
            self.add(f"Blockers: 1, important: 0, minor: 0\n[blocker] tools/reviewers.txt (trailer)\nwrong: no canonical entry for {model}. It fails.\n")
            out = self.run_it("--peek")
            self.assertIn(f"{known} known false", out)
            self.assertIn("no canonical entry", out)      # marked, never hidden

    def test_codex(self):
        bot = {"user": {"login": "chatgpt-codex-connector[bot]"}, "author_association": "NONE"}
        self.add("<!-- codex-pull-request-review-summary -->\n| table |", **bot)
        self.add("Codex Review: Didn't find any major issues.\n**Reviewed commit:** `" + HEAD[:10] + "`", **bot)
        self.add("**<sub>![P2 Badge](https://x/y)</sub>  Keep the id**\n\nBecause.", self.inline, path="src/x.c", line=1, original_commit_id=OLD, **bot)
        self.add("### Codex Review\nHere are some automated review suggestions for this pull request.", self.reviews, submitted_at="2026-12-25T11:50:00Z", commit_id=OLD, **bot)
        out = self.run_it()
        self.assertIn("2 new replies", out)
        self.assertIn("current head, B0 I0 m0", out)
        self.assertIn("[important] src/x.c:1", out)
        self.assertNotIn("stranger", out)

    def test_name_in_the_first_line(self):
        self.add("**First reading by agy (Gemini Helium)**\n\nNo defect."); self.add("The server is fine, says Muse.\n")
        out = self.run_it()
        self.assertIn("agy, 10 min", out)
        self.assertIn("unnamed, 10 min", out)

    def test_memory(self):
        self.add(FORM)
        self.assertIn("1 new", self.run_it("--peek"))
        self.assertIn("1 new", self.run_it())
        with open(self.path("state.json")) as f: self.assertNotIn("dropped", f.read())
        later = "2026-12-25T11:55:00Z"
        self.assertIn("0 new", self.run_it(since=later))
        self.comments[0].update(body=FORM + "more", updated_at="2026-12-25T11:58:00Z")
        self.assertIn("1 new", self.run_it(since=later))

    def test_nothing_is_remembered_after_an_error(self):
        self.add(FORM); self.run_it(code=1, drop=[f"{R}/pulls/7/reviews"])
        self.assertFalse(os.path.exists(self.path("state.json")))

    def test_letters(self):
        desk = self.letters("9  2026-12-25T11:57:00Z  muse  finding  muse-pr-7\n    A title\n" + "".join("    | " + l + "\n" for l in FORM.splitlines())
                            + "10  2026-12-25T11:58:00Z  dot  finding  dot-x\n    Title\n    | the server hangs when SECRETWORD\n")
        out = self.run_it("--desk", desk, "--json", self.path("out.json"))
        self.assertIn("letter 9, finding, muse-pr-7", out)
        self.assertIn("[important] src/x.c:2 (quote found)", out)
        self.assertIn("letter 10, finding, dot-x: PRIVATE WORDS", out)
        with open(self.path("out.json")) as f: kept = f.read()
        with open(self.path("state.json")) as f: kept += f.read()
        self.assertNotIn("SECRETWORD", out + kept)
        self.assertIn("0 new", self.run_it("--desk", desk, since="2026-12-25T11:55:00Z"))

    def test_terminal_codes_and_paths(self):
        self.add(FORM.replace("the result", "\x1b[2Jthe\u202e result").replace("src/x.c", "../x.c"))
        out = self.run_it()
        self.assertNotIn("\x1b", out); self.assertNotIn("\u202e", out)


if __name__ == "__main__": unittest.main()
