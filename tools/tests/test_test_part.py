"""Tests of tools/test-part on a fake checkout: configure and make write a text file as unitd, and the
"suite" reads it. Real pytest and tools/test-isolated run. Nothing touches the network.

Run: python3 -m unittest tools/tests/test_test_part.py
"""
import importlib.machinery, importlib.util, json, os, shutil, subprocess, sys, tempfile, unittest

sys.dont_write_bytecode = True
TOOL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "test-part")
_loader = importlib.machinery.SourceFileLoader("test_part_tool", TOOL)
tp = importlib.util.module_from_spec(importlib.util.spec_from_loader("test_part_tool", _loader))
_loader.exec_module(tp)

FILES = {
    "configure": """#!/bin/sh
case "$*" in
"perl --perl=good") printf 'all: good\\ngood:\\n\\ttouch build/perl\\n' >> Makefile; exit 0 ;;
perl*) echo "no perl headers"; exit 1 ;;
python*) printf 'all: python3\\npython3:\\n\\ttouch build/python\\n' >> Makefile; exit 0 ;;
ruby*) printf 'all: ruby\\nruby:\\n\\ttouch build/ruby\\n' >> Makefile; exit 0 ;;
esac
mkdir -p build/sbin
printf 'all:\\n\\tcp src/nxt_http_static.c build/sbin/unitd\\n' > Makefile
""",
    ".gitignore": "build/\nMakefile\n",
    "src/nxt_http_static.c": "good\n",
    "src/nxt_router.c": "router\n",
    "src/nxt_http_return.c": "return\n",
    "docs/a.md": "text\n",
    "test/unit/port.py": "",
    "test/pytest.ini": "[pytest]\n",
    "test/conftest.py": """def pytest_addoption(parser):
    parser.addoption("--print-log", action="store_true")
    parser.addoption("--port")
""",
    "test/test_static.py": """import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def unitd():
    with open(ROOT + "/build/sbin/unitd") as f:
        return f.read()
def test_index():
    assert "bad" not in unitd()
def test_other():
    pass
""",
    "test/test_python_x.py": """import os, pytest
from pathlib import Path
prerequisites = {'modules': {'python': 'any', 'openssl': 'any'}}
def test_app():
    if not (Path(__file__).parents[1] / "build/python").exists():
        pytest.skip("no module")
""",
    "test/test_perl_x.py": """import pytest
from pathlib import Path
prerequisites = {'modules': {'perl': 'all'}}
def test_app():
    if not (Path(__file__).parents[1] / "build/perl").exists():
        pytest.skip("no module")
""",
    "test/test_ruby_x.py": """import pytest
from pathlib import Path
prerequisites = {'modules': {'ruby': 'all'}}
def test_app():
    if not (Path(__file__).parents[1] / "build/ruby").exists():
        pytest.skip("no module")
""",
    "test/test_broken.py": "import os\ndef test_exit():\n    os._exit(1)\n",
}


class TestPart(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="test-part-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.src = os.path.join(self.tmp, "unit")
        for name, text in FILES.items():
            self.write(name, text)
        os.chmod(os.path.join(self.src, "configure"), 0o755)
        self.git("init", "-q", "-b", "master")
        self.commit("first")

    def write(self, name, text):
        path = os.path.join(self.src, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def git(self, *args):
        subprocess.run(["git", "-C", self.src, "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def branch_with_bug(self):
        self.git("checkout", "-q", "-b", "bug")
        self.write("src/nxt_http_static.c", "bad\n")
        self.commit("bug")

    def tool(self, *args):
        env = {k: v for k, v in os.environ.items() if k not in ("UNIT_SRC", "PORT", "MODE", "PYTEST_ADDOPTS")}
        env["TEST_PART_DIR"] = os.path.join(self.tmp, "work")
        r = subprocess.run([sys.executable, TOOL, "-s", self.src, *args], capture_output=True, text=True, env=env,
                           timeout=120, stdin=subprocess.DEVNULL)
        self.last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
        self.assertNotIn("Traceback", r.stderr)
        return r

    # ---- selection ----

    def listed(self, *args):
        r = self.tool("--list", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.splitlines()[:-1]

    def test_names_modules_and_node_ids(self):
        for name in ("test_static", "test_static.py", "test/test_static.py", "test_sta*"):
            self.assertEqual(self.listed(name), ["test_static.py"])
        self.assertEqual(self.listed("test_static.py::test_index"), ["test_static.py::test_index"])
        self.assertEqual(self.listed("--module", "python"), ["test_python_x.py"])
        self.assertIn("modules: python\n", self.tool("--list", "test_python_x").stdout)

    def test_bad_selection_is_exit_2(self):
        for args in ([], ["nosuch"], ["--module", "cobol"], ["test_static", "--repeat", "0"],
                     ["test_static", "--ref", "nosuch"], ["--changed", "nosuch"],
                     ["test_static", "--module-configure", "cobol --x"], ["test_static", "--module-configure", ""]):
            self.assertEqual(self.tool(*args).returncode, 2, args)

    def test_changed_uses_the_table(self):
        self.git("checkout", "-q", "-b", "b")
        self.write("src/nxt_http_static.c", "x\n")
        self.write("docs/a.md", "x\n")
        self.assertEqual(self.listed("--changed", "master"), ["test_static.py"])   # not committed yet
        self.commit("b")
        self.assertEqual(self.listed("--changed", "master", "--ref", "b"), ["test_static.py"])

    def test_changed_core_file_selects_everything(self):
        everything = sorted(f[5:] for f in FILES if f.startswith("test/test_"))
        # nxt_router.c has no row; the row of nxt_http_return.c matches no test file in this checkout.
        for path in ("src/nxt_router.c", "src/nxt_http_return.c", "test/conftest.py", "src/new.c"):
            self.write(path, "changed\n")
            self.assertEqual(self.listed("--changed", "master"), everything, path)
            self.git("checkout", "-q", "-f", "master")
            self.git("clean", "-fdq")

    def test_changed_docs_only_runs_nothing_and_says_so(self):
        self.write("docs/a.md", "x\n")
        self.assertEqual(self.tool("--changed", "master").returncode, 3)
        self.assertIn("nothing ran", self.last)

    def test_changed_new_and_deleted_test_files(self):
        self.write("test/test_new.py", "def test_a():\n    pass\n")
        os.remove(os.path.join(self.src, "test/test_static.py"))
        self.assertEqual(self.listed("--changed", "master"), ["test_new.py"])

    def test_every_row_compiles_and_expands(self):
        for regex, patterns in tp.CHANGED:
            groups = tp.re.compile(regex).groups
            for p in patterns:
                self.assertLessEqual(p.count("\\1"), groups, regex)

    # ---- runs ----

    def test_branch_is_red_and_master_is_green(self):
        self.branch_with_bug()
        r = self.tool("--ref", "bug", "--against", "master", "--changed", "master", "--repeat", "2")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertTrue(self.last.startswith("PARTIAL 1 of 5 test files | A "), self.last)
        self.assertIn("0/2 runs green, 2 tests, 0 skipped, fails test_static::test_index 2/2 | B ", self.last)
        self.assertIn("2/2 runs green", self.last)
        self.assertTrue(self.last.endswith("| not a release check"), self.last)
        logs = os.path.join(self.tmp, "work/logs")
        with open(os.path.join(logs, os.listdir(logs)[0], "summary.json")) as f:
            summary = json.load(f)
        self.assertIs(summary["release_check"], False)
        self.assertEqual(summary["targets"]["A"]["failures"], {"test_static::test_index": 2})

    def test_failure_only_on_the_other_build_is_exit_0(self):
        self.branch_with_bug()
        self.assertEqual(self.tool("--ref", "master", "--against", "bug", "test_static").returncode, 0)
        self.assertIn("fails test_static::test_index 1/1", self.last)

    def test_new_test_runs_against_the_old_build(self):
        self.write("src/nxt_http_static.c", "bad\n")
        self.commit("the bug is in master")
        self.git("checkout", "-q", "-b", "fix")
        self.write("src/nxt_http_static.c", "good\n")
        self.write("test/test_fix.py", FILES["test/test_static.py"])
        self.commit("fix")
        r = self.tool("--ref", "fix", "--against", "master", "test_fix")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("B ", self.last)
        self.assertIn("0/1 runs green, 2 tests, 0 skipped, fails test_fix::test_index 1/1", self.last)

    def test_stored_build_is_reused_and_the_checkout_stays_clean(self):
        self.assertIn("built in", self.tool("--ref", "master", "test_static").stderr)
        self.assertIn("reusing", self.tool("--ref", "master", "test_static").stderr)
        self.assertFalse(os.path.exists(os.path.join(self.src, "build")))
        logs = os.path.join(self.tmp, "work/logs")
        for session in os.listdir(logs):
            self.assertNotIn("a", os.listdir(os.path.join(logs, session)))

    def test_module_is_built_when_a_test_needs_it(self):
        self.assertEqual(self.tool("--ref", "master", "test_python_x").returncode, 0)
        self.assertIn("1 tests, 0 skipped", self.last)

    def test_missing_module_is_named_and_is_no_answer(self):
        for _ in range(2):   # perl may be there by now, so the second run builds again
            r = self.tool("--ref", "master", "test_perl_x")
            self.assertEqual(r.returncode, 3)
            self.assertIn("built in", r.stderr)
            self.assertIn("NO ANSWER, no test ran, 1 skipped", self.last)
            self.assertIn("| NOT TESTED: perl (./configure failed, see build-A.log) |", self.last)

    def test_green_with_a_missing_module_is_exit_4(self):
        self.assertEqual(self.tool("--ref", "master", "test_static", "test_perl_x").returncode, 4)
        self.assertIn("1/1 runs green, 2 tests, 1 skipped | NOT TESTED: perl", self.last)
        self.branch_with_bug()
        self.assertEqual(self.tool("--ref", "bug", "test_static", "test_perl_x").returncode, 1)
        self.assertIn("NOT TESTED: perl", self.last)

    def test_module_configure(self):
        args = ("--ref", "master", "test_static", "test_perl_x")
        self.assertEqual(self.tool(*args).returncode, 4)
        r = self.tool(*args, "--module-configure", "perl --perl=good")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("3 tests, 0 skipped | not a release check", self.last)

    def test_ruby_needs_the_rack_gem(self):
        ruby = os.path.join(self.tmp, "ruby")
        args = ("--ref", "master", "test_static", "test_ruby_x", "--module-configure", f"ruby --ruby={ruby}")
        for code, exit_code in ((1, 4), (0, 0)):   # the gem is installed between the two runs
            with open(ruby, "w") as f:
                f.write(f"#!/bin/sh\nexit {code}\n")
            os.chmod(ruby, 0o755)
            r = self.tool(*args)
            self.assertEqual(r.returncode, exit_code, r.stderr)
            self.assertEqual("NOT TESTED: ruby (no rack gem)" in self.last, bool(code), self.last)

    def test_extra_pytest_arguments(self):
        self.assertEqual(self.tool("--ref", "master", "test_static", "--pytest", "--deselect test_static.py::test_other")
                         .returncode, 0)
        self.assertIn("1/1 runs green, 1 tests", self.last)

    def test_broken_pytest_is_no_answer(self):
        self.assertEqual(self.tool("--ref", "master", "test_broken").returncode, 3)
        self.assertIn("pytest broke in 1/1 runs", self.last)

    def test_build_failure_is_exit_2(self):
        os.remove(os.path.join(self.src, "src/nxt_http_static.c"))
        self.commit("cannot build")
        r = self.tool("--ref", "master", "test_static")
        self.assertEqual(r.returncode, 2)
        self.assertIn("make", r.stderr)

    def test_checkouts_that_are_built_already(self):
        self.assertEqual(self.tool("test_static").returncode, 2)   # no build yet
        other = os.path.join(self.tmp, "other")
        shutil.copytree(self.src, other)
        with open(os.path.join(other, "src/nxt_http_static.c"), "w") as f:
            f.write("bad\n")
        for tree in (self.src, other):
            subprocess.run("./configure && make", shell=True, cwd=tree, check=True, capture_output=True)
        self.assertEqual(self.tool("test_static", "test_perl_x").returncode, 4)
        self.assertIn("NOT TESTED: every test skipped in test_perl_x.py", self.last)
        r = self.tool("test_static", "--against", other)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("(build as found): 1/1 runs green", self.last)
        self.assertIn("(build as found): 0/1 runs green", self.last)


if __name__ == "__main__":
    unittest.main()
