"""Tests of tools/pr-index without the network: merge, the classification basis, the usage errors.

Run: python3 -m unittest discover -s tools/tests -v
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PR_INDEX = os.path.join(TOOLS, "pr-index")


def item(key, typ, updated, head=None, title="t"):
    return {"key": key, "type": typ, "url": "https://example.invalid/" + key, "title": title,
            "updated_at": updated, "head": head, "draft": False, "milestone": None, "overlaps": {}}


class PrIndexTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="pr-index-test-")
        self.addCleanup(shutil.rmtree, self.root)
        os.mkdir(os.path.join(self.root, "cls"))

    def run_tool(self, *args):
        env = dict(os.environ, PR_INDEX_ROOT=self.root)
        return subprocess.run([sys.executable, PR_INDEX, *args], capture_output=True, text=True,
                              env=env, timeout=20, stdin=subprocess.DEVNULL)

    def write(self, name, data):
        with open(os.path.join(self.root, name), "w") as f:
            json.dump(data, f)

    def test_merge_marks_current_and_changed_items(self):
        now = "2026-12-16T00:00:00Z"
        self.write("raw.json", {"synced_at": now, "gone": ["o/r#1"], "items": {
            "o/r#2": item("o/r#2", "pr", now, head="bbb"),
            "o/r#3": item("o/r#3", "issue", now),
            "o/r#4": item("o/r#4", "pr", now, head="ddd"),
        }})
        # #2: classified on an older head; #3: classified on its updated_at; #4: none.
        self.write("cls/a.json", [
            {"key": "o/r#2", "basis": "aaa", "status": "ready-for-review"},
            {"key": "o/r#3", "basis": "1999-01-01T00:00:00Z", "status": "stale"},
        ])
        # A later file wins over an earlier one for the same key.
        self.write("cls/b.json", [{"key": "o/r#3", "basis": now, "status": "tracking"}])

        r = self.run_tool("merge")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("1/3 classified and current", r.stdout)

        with open(os.path.join(self.root, "index.json")) as f:
            index = json.load(f)["items"]
        self.assertFalse(index["o/r#2"]["cls_current"])
        self.assertEqual(index["o/r#2"]["cls"]["status"], "ready-for-review")
        self.assertTrue(index["o/r#3"]["cls_current"])
        self.assertEqual(index["o/r#3"]["cls"]["status"], "tracking")
        self.assertIsNone(index["o/r#4"]["cls"])

        with open(os.path.join(self.root, "INDEX.md")) as f:
            md = f.read()
        self.assertIn("(?)", md)
        self.assertIn("o/r#1", md)

    def test_merge_without_fetch_fails(self):
        r = self.run_tool("merge")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pr-index fetch", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def lines(self, *docs):
        path = os.path.join(self.root, "docs.jsonl")
        with open(path, "w") as f:
            f.writelines(json.dumps(d) + "\n" for d in docs)
        return path

    def load(self, name):
        with open(os.path.join(self.root, name)) as f:
            return json.load(f)

    def seed(self):
        now = "2026-12-16T00:00:00Z"
        self.write("raw.json", {"synced_at": now, "gone": [], "items": {
            "o/r#2": item("o/r#2", "pr", now, head="bbb"),
            "o/r#3": item("o/r#3", "issue", now)}})

    def test_classification_survives_a_new_container(self):
        self.seed()
        self.write("cls/a.json", [{"key": "o/r#2", "basis": "bbb", "status": "blocked",
                                   "plan": "after #3"}])
        r = self.run_tool("export")
        self.assertEqual(r.returncode, 0, r.stderr)
        writes = self.load("out/writes.json")
        self.assertEqual([w["path"] for w in writes], ["cls/o__r__2", "index/facts"])
        self.assertNotIn("ifVersion", writes[0])
        docs = []
        for w in writes:
            with open(w["file_path"]) as f:
                docs.append({"id": w["path"].split("/")[1], "version": 1, "data": json.load(f)})
        path = self.lines(*docs)

        shutil.rmtree(os.path.join(self.root, "cls"))      # the new container
        shutil.rmtree(os.path.join(self.root, "out"))
        self.assertIn("0/2 classified", self.run_tool("merge").stdout)
        self.assertEqual(self.run_tool("import", path).returncode, 0)
        self.assertIn("1/2 classified", self.run_tool("merge").stdout)
        self.assertEqual(self.load("index.json")["items"]["o/r#2"]["cls"]["plan"], "after #3")

        # Nothing changed: only the facts are written, over the version that was read.
        self.run_tool("export")
        self.assertEqual([(w["path"], w["ifVersion"]) for w in self.load("out/writes.json")],
                         [("index/facts", 1)])

    def test_the_latest_classification_wins(self):
        self.seed()
        new = {"key": "o/r#3", "basis": "x", "at": "2026-12-16T00:00:00Z", "status": "new"}
        path = self.lines({"id": "o__r__3", "version": 4, "data": new})
        self.write("cls/z.json", [dict(new, at="2026-12-01T00:00:00Z", status="old")])
        self.run_tool("import", path)
        self.run_tool("merge")
        self.assertEqual(self.load("index.json")["items"]["o/r#3"]["cls"]["status"], "new")
        # A later local edit goes out, guarded by the version that import saw.
        self.write("cls/z.json", [dict(new, at="2026-12-17T00:00:00Z", status="newer")])
        self.run_tool("export")
        w = self.load("out/writes.json")[0]
        self.assertEqual((w["path"], w["ifVersion"]), ("cls/o__r__3", 4))

    def test_a_bad_import_changes_nothing(self):
        good = {"key": "o/r#3", "basis": "x", "at": "2026-12-16T00:00:00Z"}
        for bad in ({"id": "o__r__4", "version": 1, "data": good}, {"id": "o__r__3"}):
            r = self.run_tool("import", self.lines({"id": "o__r__3", "version": 1, "data": good}, bad))
            self.assertEqual(r.returncode, 1)
            self.assertIn("line 2", r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            self.assertFalse(os.path.exists(os.path.join(self.root, "cls", "imported.json")))

    def test_usage_errors_exit_2(self):
        for args in ([], ["bogus"], ["show"], ["import"], ["export", "x"]):
            r = self.run_tool(*args)
            self.assertEqual(r.returncode, 2, f"{args}: {r.stdout} {r.stderr}")
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
