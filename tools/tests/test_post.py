"""Tests of tools/post: three offices in one directory, bundles in memory. Nothing touches the network.

Run: python3 -m unittest discover -s tools/tests -v
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@unittest.skipUnless(shutil.which("ssh-keygen"), "needs ssh-keygen")
class Post(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="post-test-")); self.addCleanup(shutil.rmtree, self.tmp)
        with open(self.path("signers"), "w") as f:
            for o in ("one", "two", "three"):
                subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.path(o + ".key")], check=True)
                with open(self.path(o + ".key.pub")) as k: f.write(f'post@{o},clerk@{o} namespaces="fu-bus" {k.read()}')
        with open(self.path("a.patch"), "wb") as f: f.write(b"\0\1patch\n")

    def path(self, *names): return os.path.join(self.tmp, *names)

    def post(self, office, *args, stdin="", **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("INBOX_", "POST_"))}
        clean.update(POST_OFFICE=office, POST_FILES=self.path(office), INBOX_LOG=self.path(office + ".log"), INBOX_SENDER=f"clerk@{office}",
                     INBOX_KEY=self.path(office + ".key"), INBOX_SIGNERS=self.path("signers")); clean.update(env)
        return subprocess.run([sys.executable, os.path.join(TOOLS, "post"), *args], capture_output=True, text=True, input=stdin, env=clean, timeout=60)

    def send(self, *more, to="bot@two", **env):
        r = self.post("one", "send", to, "a title", *more, **env); self.assertEqual(r.returncode, 0, r.stderr); return r.stdout.strip()

    def carry(self, a, b, **env): return self.post(b, "take", stdin=self.post(a, "pack", b).stdout, **env)

    def test_a_letter_with_a_file_and_its_receipt(self):
        mid = self.send("--file", self.path("a.patch"), "--type", "patch", "--cost-usd", "0.02")
        self.assertIn("WAITING", self.post("one", "sent").stdout)
        self.assertIn("1 new, 0 again, 0 receipts, 0 refused", self.carry("one", "two").stdout)
        box = self.post("two", "box", "bot").stdout
        for part in ("clerk@one, one -> bot@two", "fact patch  $0.02", "a title", "a.patch (8)"): self.assertIn(part, box)
        self.assertEqual(self.post("two", "save", mid, self.path("out")).returncode, 0)
        with open(self.path("out", "a.patch"), "rb") as f: self.assertEqual(f.read(), b"\0\1patch\n")
        self.assertEqual(self.post("two", "save", mid, self.path("out")).returncode, 1)         # never over an existing directory
        self.assertIn("1 receipts", self.carry("two", "one").stdout)
        self.assertIn("delivered", self.post("one", "sent").stdout)
        self.assertEqual(self.post("one", "pack", "two").stdout, "")

    def test_lost_bundles_do_no_harm(self):
        self.send("--file", self.path("a.patch"))
        self.post("one", "pack", "two")                                                         # lost on the way
        self.assertIn("1 new", self.carry("one", "two").stdout)
        self.post("two", "pack", "one")                                                         # the receipt is lost
        self.assertIn("0 new, 1 again", self.carry("one", "two").stdout)
        self.assertEqual(self.post("two", "box", "bot").stdout.count("a title"), 1)
        self.assertIn("1 receipts", self.carry("two", "one").stdout); self.assertIn("0 receipts", self.carry("two", "one").stdout)

    def test_an_old_receipt_is_written_again(self):
        self.send(); self.carry("one", "two")
        with open(self.path("two.log")) as f: first, receipt = f.read().splitlines()
        old = json.loads(receipt[receipt.index(' {"') + 1:]); old.pop("sig")
        with open(self.path("two.log"), "w") as f: f.write(f"{first}\n2020-01-01T00:00:00Z post@two ack 123456 received {json.dumps(old)}\n")
        self.assertEqual(self.post("two", "pack", "one").stdout, "")
        self.carry("one", "two"); self.assertIn("1 receipts", self.carry("two", "one").stdout)

    def test_cut_or_changed_bundles(self):
        self.send("--file", self.path("a.patch")); rows = self.post("one", "pack", "two").stdout.splitlines()
        for bundle, why in ((rows[1:], "missing"), ([rows[0].replace('"data": "', '"data": "AAAA')] + rows[1:], "hash"),
                            ([rows[0], rows[1].replace("a title", "b title")], "signature"), (["[]", "noise"], "not a row")):
            r = self.post("two", "take", stdin="\n".join(bundle)); self.assertEqual(r.returncode, 1); self.assertIn(why, r.stderr)
        self.assertEqual(self.post("two", "box", "bot").stdout, ""); self.assertFalse(os.path.exists(self.path("two")))
        self.assertIn("it is for two", self.post("three", "take", stdin="\n".join(rows)).stderr)

    def test_a_stranger_cannot_sign_for_a_letter(self):
        self.send()
        with open(self.path("one.log")) as f: line = f.read().strip()
        import hashlib
        tail = {"re": "123456", "x-fu-receipt": hashlib.sha256(line.encode()).hexdigest(), "x-fu-office": "three", "x-fu-for": "one"}
        env = dict(os.environ, INBOX_LOG=self.path("x.log"), INBOX_KEY=self.path("three.key"))
        for office, sender, why in (("three", "post@three", "no letter of ours"), ("two", "post@two", "signature"), ("two", "clerk@three", "not a letter")):
            subprocess.run([sys.executable, os.path.join(TOOLS, "inbox"), "send", "ack", "received", "--json", json.dumps(dict(tail, **{"x-fu-office": office}))],
                           env=dict(env, INBOX_SENDER=sender), check=True, capture_output=True)
            with open(self.path("x.log")) as f: forged = f.read().splitlines()[-1]
            self.assertIn(why, self.post("one", "take", stdin=json.dumps({"line": forged})).stderr)
        self.assertIn("WAITING", self.post("one", "sent").stdout)

    def test_limits(self):
        with open(self.path("big"), "wb") as f: f.write(b"x" * ((1 << 20) + 1))
        with open(self.path("bad name"), "w") as f: f.write("x")
        for f in ("big", "bad name"): self.assertEqual(self.post("one", "send", "bot@two", "t", "--file", self.path(f)).returncode, 1)
        self.send("--file", self.path("a.patch"))
        self.assertIn("full", self.carry("one", "two", POST_MAX="4").stderr)
        self.assertIn("1 new", self.carry("one", "two").stdout)                                 # it stayed with the sender


if __name__ == "__main__":
    unittest.main()
