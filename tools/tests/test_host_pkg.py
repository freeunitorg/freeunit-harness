"""tools/host-pkg/pkg.sh without root: the help, wrong usage and wrong packages. Nothing here installs anything.

The whole life of a package runs in a container: tools/tests/host-pkg/run.sh.
Run: python3 -m unittest tools.tests.test_host_pkg -v
"""
import os, subprocess, tempfile, unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOOD = {"NAME": "fu-unit-test", "SCRIPTS": "round.sh", "SCHEDULE": "* * * * *", "ROUND": "@LIB@/round.sh"}


def pkg(*args):
    return subprocess.run(["sh", os.path.join(TOOLS, "host-pkg/pkg.sh"), *args], capture_output=True, text=True, timeout=30)


class HostPkgTest(unittest.TestCase):
    def package(self, **change):
        tmp = tempfile.TemporaryDirectory(prefix="host-pkg-")
        self.addCleanup(tmp.cleanup)
        open(os.path.join(tmp.name, "round.sh"), "w").close()
        with open(os.path.join(tmp.name, "package.sh"), "w") as f:
            for name, value in {**GOOD, **change}.items():
                f.write("%s='%s'\n" % (name, value))
        return tmp.name

    def test_help(self):
        for option in ("-h", "--help"):
            r = pkg(option)
            self.assertEqual((r.returncode, r.stderr), (0, ""))
            self.assertIn("purge", r.stdout)
            self.assertNotIn("set -", r.stdout)

    def test_wrong_usage(self):
        folder = self.package()
        for args in ([], ["uninstall"], ["install", "now"], ["purge", "--yes"], ["purge", "--apply", "x"]):
            with self.subTest(args=args):
                self.assertEqual(pkg("-p", folder, *args).returncode, 2)
        self.assertEqual(pkg("-p").returncode, 2)
        self.assertEqual(pkg("-p", "/nonexistent", "doctor").returncode, 2)

    def test_wrong_package(self):
        for change in ({"NAME": ""}, {"NAME": "../x"}, {"NAME": "a b"}, {"SCRIPTS": "gone.sh"}, {"SCRIPTS": "../round.sh"},
                       {"SCRIPTS": ""}, {"ROUND": ""}, {"ROUND": "date +%s"}, {"SCHEDULE": "* * * *"}, {"DATA_MODE": "777"}):
            with self.subTest(change=change):
                r = pkg("-p", self.package(**change), "purge")
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_plain_purge_only_tells(self):
        r = pkg("-p", self.package(), "purge")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Nothing was changed", r.stdout)


if __name__ == "__main__":
    unittest.main()
