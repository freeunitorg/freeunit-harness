"""Tests of tools/bug-history.py, without the network.

Run: python3 -m unittest discover -s tools/tests -v
"""
import contextlib, importlib.util, io, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(TOOLS, "bug-history.py")
DATA = os.path.join(os.path.dirname(TOOLS), "docs", "bug-statistics")
spec = importlib.util.spec_from_file_location("bug_history", TOOL)
bh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bh)


class BugHistoryTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="bug-history-test-")
        self.addCleanup(shutil.rmtree, self.root)

    def path(self, name):
        return os.path.join(self.root, name)

    def tool(self, *args):
        return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True,
                              timeout=20, stdin=subprocess.DEVNULL)

    def git(self, *args):
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        for who in ("AUTHOR", "COMMITTER"):
            env.update({f"GIT_{who}_NAME": "t", f"GIT_{who}_EMAIL": "t@example.com"})
        subprocess.run(["git", "-C", self.root, *args], check=True, capture_output=True, env=env)

    def write(self, name, text):
        with open(self.path(name), "w") as f:
            f.write(text)
        return self.path(name)

    def test_select_takes_only_released_commits_with_a_keyword(self):
        self.git("init", "-q", "-b", "master")
        for subject, tag in (("Fixed a leak", None), ("Added a feature", "fork"),
                             ("router: fix a crash", "rel"), ("fix: not released", None)):
            self.git("commit", "-q", "--allow-empty", "-m", subject)
            if tag:
                self.git("tag", tag)
        r = self.tool("select", "-s", self.root, "-o", self.path("c"), "--fork", "fork",
                      "--release", "rel", "--master", "master")
        self.assertEqual(r.returncode, 0, r.stderr)
        got = [(x["era"], x["subject"]) for x in bh.read_jsonl(self.path("c"))]
        self.assertEqual(got, [("nginx", "Fixed a leak"), ("freeunit", "router: fix a crash")])

    def test_score_of_the_second_reader(self):
        r = self.tool("score", "-l", os.path.join(DATA, "reference-48-second.csv"),
                      "-r", os.path.join(DATA, "reference-48.csv"))
        self.assertEqual(r.stdout.splitlines(), [
            "commits in both files: 48 of 48",
            "recall:    14 of 15 defects of the reference",
            "precision: 14 of 16 defects of the labels",
            "same class: 11 of 14", "same component: 13 of 14"])

    def test_classify_keeps_known_ids_and_continues(self):
        commits = self.write("c", "".join(json.dumps(
            {"id": i, "date": "2026-05-01", "era": "freeunit", "subject": "fix", "body": "",
             "files": []}) + "\n" for i in ("a", "b")))
        answers = [
            [{"id": "a", "fix": True, "class": "leak", "component": "h1proto (keepalive)",
              "sev": "leak", "pattern": "p"}, {"id": "zzz", "fix": True}],
            [{"id": "b", "fix": False}]]
        sent = []

        def urlopen(req, timeout):
            sent.append(json.loads(req.data)["messages"][0]["content"])
            text = "ok\n" + json.dumps(answers[len(sent) - 1])
            return io.BytesIO(json.dumps(
                {"choices": [{"message": {"content": text}}], "usage": {"cost": 0.1}}).encode())

        args = ["bug-history", "classify", "-i", commits, "-o", self.path("l")]
        with mock.patch.object(bh.urllib.request, "urlopen", urlopen), \
                contextlib.redirect_stdout(io.StringIO()):
            with mock.patch.object(sys, "argv", args), self.assertRaises(SystemExit):
                bh.main()    # "b" has no answer
            with mock.patch.object(sys, "argv", args):
                bh.main()
        self.assertNotIn("\na | ", sent[1])
        with open(self.path("l")) as f:
            self.assertEqual(f.read(), "id,fix,class,component,pattern\na,1,leak,http,p\nb,0,,,\n")
        r = self.tool("totals", "-i", commits, "-l", self.path("l"))
        self.assertEqual(r.stdout, "table,a,b,count\ncommits,,,2\nmatrix,http,leak,1\n"
                                   "year,2026,freeunit,1\nmonth,2026-05,,1\n")

    def test_totals_stops_without_a_label(self):
        commits = self.write("c", '{"id": "a"}\n')
        labels = self.write("l", "id,fix,class,component,pattern\n")
        r = self.tool("totals", "-i", commits, "-l", labels)
        self.assertEqual(r.returncode, 1)
        self.assertIn("no label", r.stderr)


if __name__ == "__main__":
    unittest.main()
