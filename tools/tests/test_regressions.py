#!/usr/bin/env python3
"""Tests of tools/regressions.py: the journal check and the Fixes: scan."""
import os
import subprocess
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(TOOLS, "regressions.py")
HEADER = ("n\tarea\tintroduced\tfixed_pr\tshipped_since\ttest_in_intro\t"
          "guard\tsummary\n")


class RegressionsTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = os.path.join(self.tmp.name, "repo")
        self.journal = os.path.join(self.tmp.name, "regressions.tsv")
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        self.first = self.commit("a.c", "add a")

    def git(self, *args):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        return subprocess.run(["git", "-C", self.repo] + list(args), env=env,
                              check=True, capture_output=True,
                              text=True).stdout.strip()

    def commit(self, name, message):
        with open(os.path.join(self.repo, name), "a") as f:
            f.write(message + "\n")
        self.git("add", name)
        self.git("-c", "commit.gpgsign=false", "commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def write(self, *rows):
        with open(self.journal, "w") as f:
            f.write(HEADER + "".join("\t".join(r) + "\n" for r in rows))

    def row(self, number, sha, area="other"):
        return [number, area, sha[:12], "-", "unreleased", "no", "-", "x"]

    def run_tool(self, *args):
        return subprocess.run(
            [sys.executable, SCRIPT, "--journal", self.journal] + list(args),
            capture_output=True, text=True)

    def test_check_passes(self):
        self.write(self.row("1", self.first))
        p = self.run_tool("check", "-s", self.repo)
        self.assertEqual(p.returncode, 0, p.stdout)

    def test_check_reports_bad_rows(self):
        self.write(self.row("1", self.first, area="nowhere"),
                   self.row("1", "0" * 40))
        p = self.run_tool("check", "-s", self.repo)
        self.assertEqual(p.returncode, 1)
        for text in ("unknown area", "used twice", "not in the checkout"):
            self.assertIn(text, p.stdout)

    def test_fixes_prints_a_new_row(self):
        self.write()
        self.commit("a.c", "fix a\n\nFixes: %s (\"add a\")" % self.first[:12])
        p = self.run_tool("fixes", "-s", self.repo, self.first + "..HEAD")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.split("\t")[:3],
                         ["1", "other", self.first[:12]])

    def test_fixes_skips_a_known_row(self):
        self.write(self.row("1", self.first))
        self.commit("a.c", "fix a\n\nFixes: %s" % self.first[:12])
        p = self.run_tool("fixes", "-s", self.repo, self.first + "..HEAD")
        self.assertEqual((p.returncode, p.stdout), (0, ""))

    def test_fixes_refuses_an_unknown_commit(self):
        self.write()
        self.commit("a.c", "fix a\n\nFixes: deadbeefdead")
        p = self.run_tool("fixes", "-s", self.repo, self.first + "..HEAD")
        self.assertEqual(p.returncode, 1)
        self.assertIn("is not an earlier commit", p.stderr)


if __name__ == "__main__":
    unittest.main()
