"""Tests of tools/changes-gen.py, without a clone of the server.

The entries are from CHANGES and docs/changes.xml of FreeUnit 1.37.3.

Run: python3 -m unittest discover -s tools/tests -v
"""
import os, shutil, subprocess, sys, tempfile, unittest

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHANGES_GEN = os.path.join(TOOLS, "changes-gen.py")

XML = """\
<change_log title="unit">
<changes apply="unit" ver="1.37.3" rev="1" date="2026-11-27" time="12:00:00 +0000">
<change type="security">
<para>
the router decoded the value of a variable in a "rewrite" or a "pass"
template after it inserted the value: "$uri" and "$arg_*" were decoded a
second time, and "$host" was decoded at all.  So the action could use another
path, or another application, target, route or upstream, than the one that
the route rules matched.  After a "rewrite", a "proxy" action also sent a "?"
or "#" that the new path held as data unencoded, so the upstream got another
path and query than the router matched.  Now the router keeps the value of a
variable as data, and a "proxy" upstream gets these bytes as "%3F" and "%23".
These defects are related to the CR, LF and space in the rewritten proxy
target that 1.37.2 fixed.
</para>
<para>
The result of an njs "rewrite" or "pass" template was decoded in the same
way.  It is now kept as data too.
</para>
</change>
</changes>
<changes apply="unit" ver="1.37.1" rev="1" date="2026-10-30" time="12:00:00 +0000">
<change type="security">
<para>
update Wasmtime, wasmtime-wasi and wasmtime-wasi-http to 48.0.7 for
RUSTSEC-2026-0350 through RUSTSEC-2026-0359, RUSTSEC-2026-0361 through
RUSTSEC-2026-0364, and RUSTSEC-2026-0375 through RUSTSEC-2026-0379.
Cranelift moves to 0.135.7 with Wasmtime. The contrib C API pin is
48.0.7 too.
</para>
<para>
Update unitctl's rustls-webpki to 0.103.16 for RUSTSEC-2026-0382 and
webpki-roots to 1.0.10 for RUSTSEC-2026-0381.
</para>
<para>
The vendored C API source lock retains yanked chacha20 0.10.0 and Tokio
1.51.1 (RUSTSEC-2026-0386). These exact versions have documented audit
exceptions; no caller of the affected Tokio AsyncFd constructors was
found in the linked downstream sources.
</para>
</change>
</changes>
</change_log>
"""

CHANGES = """\

Changes with FreeUnit 1.37.3                                     27 Nov 2026

    *) Security: the router decoded the value of a variable in a "rewrite"
       or a "pass" template after it inserted the value: "$uri" and "$arg_*"
       were decoded a second time, and "$host" was decoded at all. So the
       action could use another path, or another application, target, route
       or upstream, than the one that the route rules matched. After a
       "rewrite", a "proxy" action also sent a "?" or "#" that the new path
       held as data unencoded, so the upstream got another path and query
       than the router matched. Now the router keeps the value of a variable
       as data, and a "proxy" upstream gets these bytes as "%3F" and "%23".
       These defects are related to the CR, LF and space in the rewritten
       proxy target that 1.37.2 fixed.

       The result of an njs "rewrite" or "pass" template was decoded in the
       same way. It is now kept as data too.


Changes with FreeUnit 1.37.1                                     30 Oct 2026

    *) Security: update Wasmtime, wasmtime-wasi and wasmtime-wasi-http to
       48.0.7 for RUSTSEC-2026-0350 through RUSTSEC-2026-0359,
       RUSTSEC-2026-0361 through RUSTSEC-2026-0364, and RUSTSEC-2026-0375
       through RUSTSEC-2026-0379. Cranelift moves to 0.135.7 with Wasmtime.
       The contrib C API pin is 48.0.7 too.

       Update unitctl's rustls-webpki to 0.103.16 for RUSTSEC-2026-0382 and
       webpki-roots to 1.0.10 for RUSTSEC-2026-0381.

       The vendored C API source lock retains yanked chacha20 0.10.0 and
       Tokio 1.51.1 (RUSTSEC-2026-0386). These exact versions have
       documented audit exceptions; no caller of the affected Tokio AsyncFd
       constructors was found in the linked downstream sources.


"""


class ChangesGenTest(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="changes-gen-test-")
        self.addCleanup(shutil.rmtree, self.repo)
        os.mkdir(os.path.join(self.repo, "docs"))
        self.put("docs/changes.xml", XML)
        self.put("CHANGES", CHANGES)

    def put(self, name, text):
        with open(os.path.join(self.repo, name), "w") as f:
            f.write(text)

    def run_tool(self, mode, version):
        return subprocess.run(
            [sys.executable, CHANGES_GEN, mode, version, "--repo", self.repo],
            capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)

    def test_verify_reads_all_paragraphs(self):
        for version in ("1.37.3", "1.37.1"):
            r = self.run_tool("verify", version)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_write_keeps_all_paragraphs(self):
        for version in ("1.37.3", "1.37.1"):
            r = self.run_tool("write", version)
            self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.repo, "CHANGES")) as f:
            self.assertEqual(f.read(), CHANGES)

    def test_verify_sees_a_lost_paragraph(self):
        lost = CHANGES.replace("""
       Update unitctl's rustls-webpki to 0.103.16 for RUSTSEC-2026-0382 and
       webpki-roots to 1.0.10 for RUSTSEC-2026-0381.
""", "")
        self.assertNotEqual(lost, CHANGES)
        self.put("CHANGES", lost)
        self.assertEqual(self.run_tool("verify", "1.37.1").returncode, 1)
        self.assertEqual(self.run_tool("verify", "1.37.3").returncode, 0)


if __name__ == "__main__":
    unittest.main()
