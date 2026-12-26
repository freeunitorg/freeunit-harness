"""Tests of tools/bug-stats.py build, without the network.

Run: python3 -m unittest discover -s tools/tests -v
"""
import csv, json, os, shutil, subprocess, sys, tempfile, unittest

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUG_STATS = os.path.join(TOOLS, "bug-stats.py")
DATA = os.path.join(os.path.dirname(TOOLS), "docs", "bug-statistics")


class BugStatsTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="bug-stats-test-")
        self.addCleanup(shutil.rmtree, self.root)
        self.data = os.path.join(self.root, "data")
        shutil.copytree(DATA, self.data)

    def build(self, out="out"):
        return subprocess.run(
            [sys.executable, BUG_STATS, "build", "-c", os.path.join(self.data, "config.json"),
             "-i", os.path.join(self.data, "snapshot-2026-12-23.json"),
             "-o", os.path.join(self.root, out)],
            capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)

    def rows(self, name):
        with open(os.path.join(self.root, "out", name), newline="") as f:
            return list(csv.DictReader(f))

    def edit(self, name, old, new):
        path = os.path.join(self.data, name)
        with open(path) as f:
            text = f.read()
        self.assertEqual(text.count(old), 1)
        with open(path, "w") as f:
            f.write(text.replace(old, new))

    def test_numbers_of_1_37_4(self):
        r = self.build()
        self.assertEqual(r.returncode, 0, r.stderr)
        for name in ("bug_class.csv", "bug_component.csv", "bug_matrix.csv", "bug_year.csv"):
            self.assertEqual(sum(int(x["count"]) for x in self.rows(name)), 701, name)
        self.assertEqual(self.rows("bug_month.csv")[-1],
                         {"month": "2026-12", "count": "82", "open": "0"})
        self.assertEqual(sum(int(x["bugs"]) for x in self.rows("release_prs.csv")), 82)

    def test_same_input_same_bytes(self):
        self.build("out"), self.build("again")
        names = sorted(os.listdir(os.path.join(self.root, "out")))
        self.assertEqual(len(names), 7)
        for name in names:
            with open(os.path.join(self.root, "out", name), "rb") as a, \
                 open(os.path.join(self.root, "again", name), "rb") as b:
                self.assertEqual(a.read(), b.read(), name)

    def test_commit_without_label_stops(self):
        self.edit("commit-labels.csv", "\n6c4bd867,", "\nffffffff,")
        r = self.build()
        self.assertEqual(r.returncode, 1)
        self.assertIn("commit 6c4bd867", r.stderr)

    def reopen(self, number):
        path = os.path.join(self.data, "snapshot-2026-12-23.json")
        with open(path) as f:
            snap = json.load(f)
        snap["prs"][number].update(state="open", merged=False)
        with open(path, "w") as f:
            json.dump(snap, f)

    def test_open_pull_requests(self):
        # 992 gives 3 bugs, 993 gives 1, and 1131 is the alternative to another one.
        self.edit("pr-labels.csv", "\n992,--pid none,feature,,,,,\n",
                  "\n992,--pid none,bug,process,logic,,,3\n")
        self.edit("pr-labels.csv", "\n993,--control none,feature,,,,,\n",
                  "\n993,--control none,bug,process,logic,,,\n")
        self.reopen("1131")
        r = self.build()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.rows("bug_month.csv")[-1],
                         {"month": "2026-12", "count": "82", "open": "4"})

    def test_open_bugs_must_be_a_number(self):
        self.reopen("1150")
        self.edit("pr-labels.csv", ",several,several,not stated,,11\n", ",several,several,not stated,,many\n")
        r = self.build()
        self.assertEqual(r.returncode, 1)
        self.assertIn('PR 1150: open_bugs "many"', r.stderr)

    def test_unknown_class_stops(self):
        self.edit("commit-labels.csv", "\n6c4bd867,bug,router,race,", "\n6c4bd867,bug,router,security,")
        r = self.build()
        self.assertEqual(r.returncode, 1)
        self.assertIn('unknown class "security"', r.stderr)

    def test_commit_and_pull_request_labels_must_agree(self):
        self.edit("commit-labels.csv", "\n6c4bd867,bug,router,race,", "\n6c4bd867,internal,,,")
        r = self.build()
        self.assertEqual(r.returncode, 1)
        self.assertIn("PR 1111", r.stderr)


if __name__ == "__main__":
    unittest.main()
