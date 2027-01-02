"""tools/merge-ready: the answer for a head from check runs and comment lines."""
import importlib.machinery
import importlib.util
import os
import subprocess
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
loader = importlib.machinery.SourceFileLoader("merge_ready", TOOLS + "/merge-ready")
mr = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(mr)

HEAD = "a" * 40
OLD = "b" * 40
CLEAN = [f"Review-gate: astra {HEAD} 0/0/0", f"Review-gate: dsh {HEAD} 0/0/0"]


def comment(body, login="andypost", at=0):
    return {"body": body, "user": {"login": login}, "created_at": f"{at:04}"}


def data(*bodies, checks=("success",), comments=None, **pr):
    return {
        "pr": dict({"head": {"sha": HEAD}, "base": {"ref": "master"}, "state": "open",
                    "mergeable": True, "draft": False}, **pr),
        "checks": [{"name": f"job {i}", "status": "completed" if c else "in_progress",
                    "conclusion": c} for i, c in enumerate(checks)],
        "statuses": [],
        "runs": [],
        "inline": [],
        "comments": comments if comments is not None else
                    [comment(b, at=i) for i, b in enumerate(bodies)],
    }


def answer(d, same=lambda sha: False):
    return mr.decide(d, {"andypost"}, same)[0]


class Decide(unittest.TestCase):
    def test_all_clean(self):
        self.assertEqual(answer(data(*CLEAN)), "YES")
        self.assertEqual(answer(data("\n".join(CLEAN) + "\r\n")), "YES")

    def test_a_missing_review_waits(self):
        self.assertEqual(answer(data(CLEAN[0])), "WAITING")
        self.assertEqual(answer(data()), "WAITING")

    def test_any_open_finding_blocks(self):
        for counts in ("1/0/0", "0/1/0", "0/0/1"):
            self.assertEqual(answer(data(CLEAN[0], f"Review-gate: dsh {HEAD} {counts}")), "NO")

    def test_the_last_verdict_holds(self):
        found = f"Review-gate: dsh {HEAD} 0/1/0"
        self.assertEqual(answer(data(found, *CLEAN)), "YES")
        self.assertEqual(answer(data(*CLEAN, found)), "NO")

    def test_waiver(self):
        found = f"Review-gate: dsh {HEAD} 0/0/2"
        one = f"Review-gate-waive: dsh {HEAD} 1 goes to 1.38"
        self.assertEqual(answer(data(CLEAN[0], found, one)), "NO")
        self.assertEqual(answer(data(CLEAN[0], found, one, one)), "YES")
        # A waiver before the verdict, or without a reason, is none.
        self.assertEqual(answer(data(CLEAN[0], one, one, found)), "NO")
        bare = f"Review-gate-waive: dsh {HEAD} 2"
        self.assertEqual(answer(data(CLEAN[0], found, bare)), "NO")

    def test_lines_that_do_not_count(self):
        other = [comment("\n".join(CLEAN), login="someone")]
        self.assertEqual(answer(data(comments=other)), "WAITING")
        for body in ("\n".join("> " + x for x in CLEAN),
                     "```\n" + "\n".join(CLEAN) + "\n```",
                     "\n".join(x.replace(HEAD, HEAD[:10]) for x in CLEAN)):
            self.assertEqual(answer(data(body)), "WAITING", body)

    def test_ci(self):
        self.assertEqual(answer(data(*CLEAN, checks=("success", "failure"))), "NO")
        self.assertEqual(answer(data(*CLEAN, checks=("success", None))), "WAITING")
        self.assertEqual(answer(data(*CLEAN, checks=())), "WAITING")
        self.assertEqual(answer(data(*CLEAN, checks=("skipped",))), "WAITING")
        self.assertEqual(answer(data(*CLEAN, checks=("success", "cancelled"))), "NO")
        d = data(*CLEAN, checks=("cancelled", "success"))
        d["checks"][0]["name"] = d["checks"][1]["name"]
        self.assertEqual(answer(d), "YES")
        d = data(*CLEAN)
        d["runs"] = [{"name": "build", "status": "queued"}]
        self.assertEqual(answer(d), "WAITING")

    def test_codex(self):
        def codex(flag):
            return comment('<!-- codex-review-state:v1 {"code_review":{"commit_sha":"x",'
                           f'"has_unresolved_findings":{flag}}}}} -->', login=mr.CODEX_LOGIN)
        clean = comment("\n".join(CLEAN))
        self.assertEqual(answer(data(comments=[clean, codex("false")])), "YES")
        self.assertEqual(answer(data(comments=[clean, codex("true")])), "NO")
        checked = comment(f"Review-gate: codex {HEAD} 0/0/0", at=1)
        self.assertEqual(answer(data(comments=[clean, codex("true"), checked])), "YES")

    def test_codex_that_did_not_run(self):
        # What the summary comment holds after "You have reached your Codex usage limits".
        d = data(*CLEAN)
        d["comments"].append(comment(
            '<!-- codex-review-state:v1 {"code_review":{"commit_sha":"' + HEAD + '",'
            '"has_any_findings":true,"has_unresolved_findings":true,"status":"failed"}} -->',
            login=mr.CODEX_LOGIN))
        self.assertEqual(answer(d), "YES")
        d["inline"] = [comment("P1", login=mr.CODEX_LOGIN)]
        self.assertEqual(answer(d), "NO")

    def test_a_reviewer_that_is_not_asked_for(self):
        self.assertEqual(answer(data(*CLEAN, f"Review-gate: dot {HEAD} 0/0/1")), "NO")
        self.assertEqual(answer(data(*CLEAN, f"Review-gate: dot {HEAD} 0/0/1",
                                     f"Review-gate-waive: dot {HEAD} 1 goes to 1.38")), "YES")
        self.assertEqual(answer(data(*CLEAN, f"Review-gate: opus {OLD} 0/1/0")), "YES")
        self.assertEqual(answer(data(f"Review-gate: opus {HEAD} 0/0/0")), "WAITING")

    def test_notes(self):
        def notes(*bodies):
            return mr.decide(data(*bodies), {"andypost"})[2]
        self.assertEqual(notes(*CLEAN), [])
        self.assertIn("cannot read", notes(f"Review-gate: astra {HEAD[:10]} 0/0/0")[0])
        review = f"Reviewed `{HEAD}`\n\nReviewed-by: GPT-6.3-Astra\n"
        self.assertIn("astra review of this head", notes(review)[0])
        self.assertEqual(notes(review, *CLEAN), [])
        self.assertEqual(notes(review.replace(HEAD, OLD)), [])

    def test_pull_request_state(self):
        self.assertEqual(answer(data(*CLEAN, state="closed")), "NO")
        self.assertEqual(answer(data(*CLEAN, mergeable=False)), "NO")
        self.assertEqual(answer(data(*CLEAN, mergeable=None)), "WAITING")
        self.assertEqual(answer(data(*CLEAN, draft=True)), "WAITING")
        # A draft does not hide a finding.
        found = f"Review-gate: dsh {HEAD} 0/1/0"
        self.assertEqual(answer(data(*CLEAN, found, draft=True)), "NO")

    def test_carry_over(self):
        old = [x.replace(HEAD, OLD) for x in CLEAN]
        self.assertEqual(answer(data(*old)), "WAITING")
        self.assertEqual(answer(data(*old), lambda sha: True), "YES")
        # The newest reviewed head with the same code decides.
        newer = f"Review-gate: dsh {'c' * 40} 0/1/0"
        self.assertEqual(answer(data(*old, newer), lambda sha: True), "NO")


class Record(unittest.TestCase):
    def test_json_entry(self):
        d = data(CLEAN[0], f"Review-gate: dsh {HEAD} 0/0/1",
                 f"Review-gate-waive: dsh {HEAD} 1 goes to 1.38")
        entry = mr.record("o/r", 7, HEAD, *mr.decide(d, {"andypost"}))
        self.assertEqual((entry["pr"], entry["answer"]), ("o/r#7", "YES"))
        dsh = [c for c in entry["checks"] if c["id"] == "dsh"][0]
        self.assertEqual((dsh["state"], dsh["open"]["minor"], dsh["waived"]),
                         ("clean", 1, 1))
        self.assertEqual(entry["waivers"], [{"from": "dsh", "count": 1, "by": "andypost",
                                             "why": "goes to 1.38"}])


class Digest(unittest.TestCase):
    def test_rebase_is_the_same_change_and_an_edit_is_not(self):
        with tempfile.TemporaryDirectory() as repo:
            def git(*args):
                return subprocess.run(
                    ("git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t",
                     "-c", "commit.gpgsign=false") + args,
                    check=True, capture_output=True).stdout

            def commit(text):
                with open(repo + "/f.py", "w") as f:
                    f.write(text)
                git("add", "f.py")
                git("commit", "-qm", "x")
                return mr.digest(git("diff", "--full-index", "HEAD~1", "HEAD"))

            git("init", "-q")
            git("commit", "-qm", "root", "--allow-empty")
            body = "".join(f"line{i}\n" for i in range(20))
            commit(body)
            first = commit(body.replace("line15\n", "line15\n    added\n"))
            commit(body)
            commit("new top\n" + body)
            moved = commit("new top\n" + body.replace("line15\n", "line15\n    added\n"))
            commit("new top\n" + body)
            indented = commit("new top\n" + body.replace("line15\n", "line15\nadded\n"))
            self.assertEqual(first, moved)
            self.assertNotEqual(first, indented)

    def test_every_file_counts_except_the_changelog(self):
        with tempfile.TemporaryDirectory() as repo:
            def commit(path, text):
                full = os.path.join(repo, path)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w") as f:
                    f.write(text)
                git = ("git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t",
                       "-c", "commit.gpgsign=false")
                subprocess.run(git + ("add", "-A"), check=True)
                subprocess.run(git + ("commit", "-qm", path), check=True)
                return mr.change(repo, "base", "HEAD")

            subprocess.run(("git", "init", "-q", "-b", "work", repo), check=True)
            with self.assertRaises(mr.Unknown):
                mr.change(repo, "base", "HEAD")
            subprocess.run(("git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t",
                            "-c", "commit.gpgsign=false", "commit", "-qm", "root",
                            "--allow-empty"), check=True)
            subprocess.run(("git", "-C", repo, "branch", "base"), check=True)
            first = commit("pkg/docker/Makefile", "a\n")
            self.assertEqual(first, commit("docs/changes.xml", "entry\n"))
            self.assertEqual(first, commit("CHANGES", "entry\n"))
            self.assertNotEqual(first, commit(".github/workflows/x.yml", "a\n"))


if __name__ == "__main__":
    unittest.main()
