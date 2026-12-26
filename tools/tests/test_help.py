"""Every command of tools/ answers -h and --help: the text on stdout, exit 0, and nothing else happens.

A command that does not know --help may start its work instead, or take the word for an argument. Each command runs in its
own empty directory and home. Programs that reach other machines or start containers are replaced by a stub that fails.

Run: python3 -m unittest tools.tests.test_help -v
"""
import concurrent.futures, glob, os, subprocess, sys, tempfile, unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MORE = ["hooks/install", "gates/run-gates", "gates/atomic_check.py", "perf-lab/scaling/run.sh"]
MORE += ["session-extract/%s.py" % n for n in ("agy", "claude", "codex", "dsh", "pi")]
# session-extract/opencode.py is not in the list yet: pull request 50 writes it anew.
STUBS = ("curl", "docker", "gh", "podman", "rsync", "scp", "ssh", "tmux")


def commands():
    """Each file directly in tools/ with a #! line, and MORE. A new command is tested without a change here."""
    found = []
    for path in sorted(glob.glob(os.path.join(TOOLS, "*"))):
        if os.path.isfile(path):
            with open(path, "rb") as f:
                if f.read(2) == b"#!":
                    found.append(os.path.basename(path))
    return found + MORE


def ask(name, option):
    """What is wrong with the answer of one command, or None."""
    path = os.path.join(TOOLS, name)
    if not os.access(path, os.X_OK):
        return "not executable"
    with tempfile.TemporaryDirectory(prefix="help-test-") as tmp:
        work, home, stubs = (os.path.join(tmp, d) for d in ("work", "home", "stubs"))
        for d in (work, home, stubs):
            os.mkdir(d)
        for s in STUBS:
            with open(os.path.join(stubs, s), "w") as f:
                f.write("#!/bin/sh\necho \"$0 was called\" >&2\nexit 97\n")
            os.chmod(f.name, 0o755)
        env = {"PATH": stubs + os.pathsep + os.environ["PATH"], "HOME": home, "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            r = subprocess.run([path, option], cwd=work, env=env, capture_output=True, text=True, timeout=30,
                               stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return "still running after 30 seconds"
        if r.returncode:
            return "exit %d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[-200:])
        if not r.stdout.strip():
            return "no text on stdout"
        if r.stderr:
            return "text on stderr: " + r.stderr.strip()[-200:]
        if os.listdir(work) or os.listdir(home):
            return "it wrote files"
    return None


class HelpTest(unittest.TestCase):
    def test_every_command_answers_help(self):
        jobs = [(name, option) for name in commands() for option in ("-h", "--help")]
        self.assertGreater(len(jobs), 60)
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            for (name, option), wrong in zip(jobs, pool.map(lambda j: ask(*j), jobs)):
                with self.subTest(command=name, option=option):
                    self.assertIsNone(wrong)

    def test_check_style_does_not_take_an_option_for_a_base(self):
        # Before, the whitespace gate was skipped with a warning, and the rest could pass.
        r = subprocess.run([os.path.join(TOOLS, "check-style"), "--all"], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("unknown option: --all", r.stderr)


if __name__ == "__main__":
    unittest.main()
