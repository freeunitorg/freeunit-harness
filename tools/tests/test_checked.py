"""Tests of tools/checked on two small git repositories. Nothing touches the network.

Run: python3 -m unittest discover -s tools/tests -v
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

TOOL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "checked")
OURS, BOT = "checker@claude", "muse@desk"


class Checked(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="checked-test-")); self.addCleanup(shutil.rmtree, self.tmp)
        self.repo("src", "a.c", "int a;\nint limit = 30;\n", "1.0")
        self.repo("docs", "page.rst", "The default\n   is 30.  Twice. Twice.\n", "d1")
        self.commit = self.git("docs", "rev-parse", "d1").strip()

    def path(self, *names): return os.path.join(self.tmp, *names)

    def git(self, where, *args):
        return subprocess.run(["git", "-C", self.path(where), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                               *args], check=True, capture_output=True, text=True).stdout

    def repo(self, name, file, text, tag):
        if not os.path.isdir(self.path(name)): os.mkdir(self.path(name)); self.git(name, "init", "-q")
        with open(self.path(name, file), "w") as f: f.write(text)
        self.git(name, "add", "."); self.git(name, "commit", "-qm", tag); self.git(name, "tag", tag)

    def run_tool(self, copy, *args, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("INBOX_", "CHECKED_"))}
        clean.update(CHECKED_LOG=self.path(copy + ".log"), INBOX_LOG=self.path(copy + "-bus.log"), INBOX_SENDER=OURS); clean.update(env)
        return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True, env=clean, timeout=30)

    def add(self, copy, verdict="holds", phrase="The default is 30.", code="a.c:2", ref="1.0", **env):
        return self.run_tool(copy, "add", verdict, phrase, "--page", f"docs:page.rst@{self.commit}", "--code", code, "--ref", ref,
                             "--src", self.path("src"), "--docs", self.path("docs"), **env)

    def text(self, copy):
        with open(self.path(copy + ".log")) as f: return f.read()

    def states(self, copy): return [l.split()[0] for l in self.run_tool(copy, "list").stdout.splitlines() if not l.startswith(" ")]

    def test_add_refuses_what_is_not_there(self):
        for wrong in (dict(phrase="The default is 31."), dict(phrase="Twice."), dict(code="a.c:9"), dict(code="b.c:1"), dict(ref="2.0")):
            self.assertEqual(self.add("a", **wrong).returncode, 1, wrong)
        r = self.run_tool("a", "add", "holds", "The default is 30.", "--page", f"docs:page.rst@{self.commit}", "--code", "a.c:2", "--ref", "1.0",
                          "--src", self.path("src"), "--docs", self.path("docs"), "--note", "n" * 4000)
        self.assertEqual(r.returncode, 1); self.assertIn("too long", r.stderr)
        self.assertFalse(os.path.exists(self.path("a.log")))
        r = self.add("a"); self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.path("a-bus.log")) as f: self.assertEqual(f.read(), self.text("a"))    # the bus got the same line

    def test_copies_agree_in_any_order(self):
        self.add("a"); self.add("b", "fails", INBOX_SENDER=BOT)
        self.run_tool("a", "merge", self.path("b.log")); self.run_tool("b", "merge", self.path("a.log"))
        self.assertEqual(self.text("a"), self.text("b"))
        self.assertIn("took 0, refused 0, 2 records", self.run_tool("a", "merge", self.path("b.log")).stdout)
        self.assertEqual(self.states("a"), ["holds"])                                          # the bot does not overrule us

    def test_states(self):
        self.add("a", INBOX_SENDER=BOT); self.assertEqual(self.states("a"), ["reported"])
        self.add("a"); self.add("a", "fails", INBOX_SENDER="maintainer@sh"); self.assertEqual(self.states("a"), ["disputed"])

    def test_merge_skips_other_lines(self):
        with open(self.path("x"), "w") as f: f.write('2026-12-24T10:00:00Z a@sh fact 123456 hello {"x-fu-check":"holds"}\nnoise\n\n')
        self.assertIn("took 0, refused 0", self.run_tool("a", "merge", self.path("x")).stdout)

    @unittest.skipUnless(shutil.which("ssh-keygen"), "needs ssh-keygen")
    def test_signed(self):
        for name in ("ours", "other"): subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.path(name)], check=True)
        with open(self.path("ours.pub")) as k, open(self.path("signers"), "w") as f: f.write(f'{OURS} namespaces="fu-bus" {k.read()}')
        self.add("a", INBOX_KEY=self.path("ours"))
        self.add("b", "fails", INBOX_KEY=self.path("other")); self.add("c", "fails")
        r = self.run_tool("d", "merge", *(self.path(n + ".log") for n in "abc"), INBOX_SIGNERS=self.path("signers"))
        self.assertEqual(r.returncode, 1); self.assertIn("took 1, refused 2", r.stdout); self.assertEqual(self.states("d"), ["holds"])

    def test_moved(self):
        self.add("a")
        self.repo("src", "a.c", "int new;\nint a;\nint  limit = 30;\n", "1.1"); self.repo("src", "a.c", "int limit = 60;\n", "1.2")
        look = lambda ref: self.run_tool("a", "moved", "--ref", ref, "--src", self.path("src")).stdout
        self.assertIn("line there holds in 1.0  a.c:3", look("1.1")); self.assertIn("LINE GONE", look("1.2")); self.assertEqual(look("1.0"), "")


if __name__ == "__main__":
    unittest.main()
