"""Tests of tools/unit-callees on a tiny C tree with its own configure and make -n.

They need clang and git. Without clang the tests are skipped on a developer's
machine and fail in CI, so that CI cannot pass without running them.

Run: python3 -m unittest discover -s tools/tests -p test_unit_callees.py -v
"""
import os, shutil, subprocess, sys, tempfile, textwrap, unittest

sys.dont_write_bytecode = True
TOOL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "unit-callees")

FIXTURE = {
    "configure": """\
        #!/bin/sh
        printf 'all:\\n' > Makefile
        for f in a b; do
            printf '\\t%s -c -O -Werror -Isrc -o %s.o src/%s.c\\n' "$CC" $f $f >> Makefile
        done
        """,
    "src/t.h": """\
        typedef struct { int (*open)(int); void (*close)(int); } proto_t;
        typedef struct { void (*handler)(int); } work_t;
        extern const proto_t table[];
        int add(int v);
        void swallow(int v);
        char *text(int v);
        void post(work_t *w, void (*fn)(int));

        static inline __attribute__((always_inline)) int
        inlined(int v)
        {
            return add(v);
        }
        """,
    "src/a.c": """\
        #include <t.h>

        void entry(int v);
        void first(int v);

        void
        entry(int v)
        {
            work_t  w;

            swallow(v);
            table[v].close(v);
            post(&w, first);
        }


        void
        first(int v)
        {
            (void) inlined(v);
            (void) text(v);
        }


        void
        blind(void (*fn)(int))
        {
            fn(1);
        }
        """,
    "src/b.c": """\
        #include <stdlib.h>
        #include <t.h>

        static int
        helper(int v)
        {
            if (v > 3) {
                return -1;
            }

            return v;
        }


        static void
        on_close(int v)
        {
        }


        const proto_t table[] = {
            { helper, on_close },
        };


        int
        add(int v)
        {
            int  res;

            res = helper(v);

            return res;
        }


        void
        swallow(int v)
        {
            if (add(v) != 0) {
                return;
            }
        }


        char *
        text(int v)
        {
            return malloc(v);
        }


        void
        post(work_t *w, void (*fn)(int))
        {
            w->handler = fn;
        }
        """,
}


def at(name, code):
    """The line number of the first line of a fixture file that is `code`."""
    lines = [l.strip() for l in textwrap.dedent(FIXTURE[name]).split("\n")]
    return lines.index(code) + 1


@unittest.skipUnless(shutil.which("clang") or os.environ.get("CI"), "needs clang")
class Callees(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.src = os.path.join(cls.tmp.name, "src")
        for name, text in FIXTURE.items():
            path = os.path.join(cls.src, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(textwrap.dedent(text))
        os.chmod(os.path.join(cls.src, "configure"), 0o755)
        cls.git("init", "-q")
        cls.commit("first")
        cls.index = os.path.join(cls.tmp.name, "index.json")
        p = cls.tool("index", "--src", cls.src, "--configure", "")
        if p.returncode:
            raise AssertionError(p.stderr)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def git(cls, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "-c", "commit.gpgsign=false", *args], cwd=cls.src, check=True)

    @classmethod
    def commit(cls, message):
        cls.git("add", "-A")
        cls.git("commit", "-q", "-m", message)

    @classmethod
    def tool(cls, *args, index=None):
        return subprocess.run([sys.executable, TOOL, "--index", index or cls.index, *args],
                              capture_output=True, text=True)

    def show(self, *args):
        p = self.tool("show", *args)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def line(self, out, name):
        found = [l for l in out.splitlines() if l.split()[1:2] == [name]]
        self.assertEqual(len(found), 1, out)
        return found[0]

    def test_callee_in_another_file_with_depth(self):
        out = self.show("entry")
        self.assertTrue(self.line(out, "swallow").startswith("  1  "))
        self.assertTrue(self.line(out, "add").startswith("  2  "))
        self.assertIn("src/b.c:%d-" % at("src/b.c", "swallow(int v)"), self.line(out, "swallow"))
        self.assertNotIn("add ", self.show("entry", "--depth", "1"))

    def test_pointer_call_takes_the_right_field(self):
        out = self.show("entry", "--depth", "1")
        self.assertIn("pointer, 1 of 1", self.line(out, "on_close"))
        self.assertNotIn("helper", out)

    def test_function_passed_as_argument(self):
        self.assertIn("passed to post", self.line(self.show("entry"), "first"))

    def test_return_notes(self):
        out = self.show("entry")
        self.assertIn("may return -1", self.line(out, "add"))
        self.assertIn("returns nothing; may fail inside: add", self.line(out, "swallow"))
        self.assertIn("may return NULL", self.line(out, "text"))
        self.assertNotIn("may", self.line(out, "on_close"))

    def test_inlined_code_belongs_to_the_call_site(self):
        out = self.show("first", "--depth", "1")
        call = at("src/a.c", "(void) inlined(v);")
        self.assertIn("from first:%d" % call, self.line(out, "add"))
        self.assertIn("src/a.c:%d-%d" % (call - 2, call + 2),
                      self.line(self.show("entry"), "first"))

    def test_callers(self):
        out = self.show("add", "--only", "callers")
        self.assertIn("calls add at line %d" % at("src/b.c", "if (add(v) != 0) {"),
                      self.line(out, "swallow"))
        self.assertIn("calls add at line %d" % at("src/a.c", "(void) inlined(v);"),
                      self.line(out, "first"))

    def test_range_selects_a_function_that_it_touches(self):
        call = at("src/a.c", "(void) inlined(v);")
        self.assertIn("1 function(s)", self.show("src/a.c:%d-%d" % (call, call)))
        self.assertIn("3 function(s)", self.show("src/a.c"))

    def test_unknown_pointer_is_reported(self):
        self.assertIn("target unknown", self.show("blind"))

    def test_unknown_name_and_missing_index_fail(self):
        self.assertEqual(self.tool("show", "nope").returncode, 2)
        self.assertEqual(self.tool("show", "add", index="/nonexistent/x").returncode, 2)

    def test_index_leaves_the_source_tree_alone(self):
        self.assertEqual(sorted(os.listdir(self.src)), [".git", "configure", "src"])

    def test_a_file_that_does_not_compile_fails_the_index(self):
        self.git("checkout", "-q", "-b", "broken")
        with open(os.path.join(self.src, "src", "b.c"), "a") as f:
            f.write("int broken( {\n")
        self.commit("broken")
        out = os.path.join(self.tmp.name, "broken.json")
        try:
            p = self.tool("index", "--src", self.src, "--configure", "", index=out)
        finally:
            self.git("checkout", "-q", "-")
        self.assertEqual(p.returncode, 2, p.stdout)
        self.assertFalse(os.path.exists(out))


if __name__ == "__main__":
    unittest.main()
