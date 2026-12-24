"""Tests of tools/signals and of the signed lines of tools/inbox. A fake gh answers from files; nothing touches the network.

Run: python3 -m unittest discover -s tools/tests -v
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A, B = "a" * 40, "b" * 40
R = "repos/o/r"
GH = '''#!/usr/bin/env python3
import json, os, sys
d = json.load(open(os.environ["FAKE_GH"])); p = sys.argv[2]
for cut in ("&per_page=100&page=1", "?per_page=100&page=1"): p = p.replace(cut, "")
if p not in d: sys.exit("gh: HTTP 404 " + p)
if d[p] == "broken": sys.exit("gh: HTTP 502")
print(json.dumps(d[p]))
'''


class Bus(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="signals-test-")); self.addCleanup(shutil.rmtree, self.tmp)
        gh = self.path("gh")
        with open(gh, "w") as f: f.write(GH)
        os.chmod(gh, 0o755)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("SIGNALS_", "INBOX_", "BENCH_"))}
        self.env.update(SIGNALS_GH=gh, FAKE_GH=self.path("gh.json"), SIGNALS_NOW="2026-12-24T12:00:00Z", SIGNALS_WAIT="0",
                        INBOX_LOG=self.path("bus.log"), INBOX_SENDER="watcher@sh", BENCH_LOCK=self.path("lock"))

    def path(self, name): return os.path.join(self.tmp, name)

    def run_tool(self, tool, *args, stdin="", **env):
        return subprocess.run([sys.executable, os.path.join(TOOLS, tool), *args], capture_output=True, text=True, input=stdin,
                              env=dict(self.env, **env), timeout=30)


class PullRequests(Bus):
    def setUp(self):
        super().setUp()
        self.pr = {"number": 7, "state": "open", "draft": False, "mergeable": True, "merged_at": None, "closed_at": None, "head": {"sha": A},
                   "author_association": "MEMBER", "labels": []}
        self.runs, self.comments, self.stone, self.release = [], [], 4, None

    def ci(self, conclusion, status="completed", number=1, workflow=1, at="2026-12-24T10:00:00Z"):
        self.runs.append(dict(workflow_id=workflow, event="pull_request", run_number=number, status=status, conclusion=conclusion, created_at=at))

    def review(self, body, who="MEMBER"): self.comments.append(dict(id=len(self.comments) + 1, updated_at="2026-12-24T10:30:00Z", body=body, author_association=who))

    def next(self, *args, **env):
        r = self.run_tool("signals", "next", "agent", *args, **env); self.assertEqual(r.returncode, 0, r.stderr); return r.stdout

    def round(self, *args, ok=True, **extra):
        p, sha = self.pr, self.pr["head"]["sha"]
        item = dict(number=7, milestone={"number": self.stone} if self.stone else None, state=p["state"], closed_at=p["closed_at"], pull_request={"merged_at": p["merged_at"]})
        d = {f"{R}/milestones?state=all": [dict(title="1.0", number=4)], f"{R}/issues?milestone=4&state=all": [item] if self.stone else [],
             f"{R}/issues/7": item, f"{R}/pulls/7": p, f"{R}/actions/runs?head_sha={sha}": {"workflow_runs": self.runs},
             f"{R}/issues/7/comments": self.comments, **({f"{R}/releases/tags/1.0": self.release} if self.release else {}), **extra}
        with open(self.env["FAKE_GH"], "w") as f: json.dump(d, f)
        r = self.run_tool("signals", "pr", "o/r", "1.0", "--gate", "DeepSeek", *args)
        self.assertEqual(r.returncode == 0, ok, r.stderr)
        return [json.loads(l[l.index(' {"') + 1:])["x-fu-signal"] for l in r.stdout.splitlines()]

    def test_the_way_of_a_change_and_each_signal_once(self):
        self.assertEqual(self.round(), ["opened"])
        self.ci("success"); self.assertEqual(self.round(), ["ci-green"])
        self.assertEqual(self.round(), [])
        self.review(f"**DeepSeek review of {A[:8]}**\n\nBlockers: 0, important: 0")
        self.assertEqual(self.round(), ["review-clean", "ready"])
        self.assertEqual(self.round(), [])
        self.assertIn("ready to merge", self.run_tool("signals", "todo", "maintainer").stdout)
        self.pr.update(state="closed", merged_at="2026-12-24T11:30:00Z", closed_at="2026-12-24T11:30:00Z")
        self.assertEqual(self.round(), ["merged"])
        self.assertEqual(self.round(), [])
        self.assertEqual(self.run_tool("signals", "todo", "maintainer").stdout, "")

    def test_a_new_head_makes_the_old_results_void(self):
        self.ci("success"); self.review(f"DeepSeek review of {A[:8]}\nBlockers: 0"); self.round()
        self.pr["head"]["sha"], self.runs = B, []
        self.assertEqual(self.round(), ["pushed", "not-ready"])
        self.ci("success")
        self.assertEqual(self.round(), ["ci-green"])             # the review was of the old head

    def test_a_cancelled_run_next_to_a_finished_one(self):
        self.ci("success"); self.ci("cancelled", number=2); self.assertIn("ci-green", self.round())

    def test_ci(self):
        self.ci("success", at="2026-12-24T11:59:00Z"); self.assertEqual(self.round(), ["opened"])   # more runs may appear
        self.runs = []; self.ci("success"); self.ci(None, "queued", workflow=2); self.assertEqual(self.round(), [])
        self.runs = []; self.ci("success"); self.ci("cancelled", workflow=2); self.assertEqual(self.round(), ["ci-stuck"])
        self.ci("success", number=2, workflow=2); self.assertEqual(self.round(), ["ci-green"])      # the newest run counts
        self.ci("failure", number=3, workflow=2); self.assertEqual(self.round(), ["ci-red"])
        self.ci(None, "in_progress", number=4, workflow=2); self.assertEqual(self.round(), [])
        self.assertIn("CI failed", self.run_tool("signals", "todo", "agent").stdout)

    def test_a_review_counts_only_with_a_written_verdict_of_a_trusted_author_for_this_head(self):
        self.ci("success")
        self.review(f"DeepSeek review of {A[:8]}\nBlockers: 0", who="NONE")
        self.review(f"DeepSeek review of {B[:8]}\nBlockers: 0. Fixed in {A[:8]}")
        self.assertEqual(self.round(), ["opened", "ci-green"])
        self.review(f"Review by Claude Fable 5.2 of {A[:8]}. No blocker."); self.assertEqual(self.round(), ["review-new"])
        self.review(f"DeepSeek review of {A[:8]}\n**Blockers:** 1"); self.assertEqual(self.round(), ["review-blocker"])
        self.review(f"DeepSeek review of {A[:8]}\nBlockers: 0"); self.assertEqual(self.round(), ["review-clean"])
        self.comments[2]["body"] += "\nBlockers: 0"; self.assertEqual(self.round(), ["review-clean", "ready"])   # Fable's was still unread

    def test_conflict_draft_hold_and_the_maintainers_yes(self):
        self.ci("success"); self.review(f"DeepSeek review of {A[:8]}\nBlockers: 0"); self.pr.update(mergeable=False)
        self.assertEqual(self.round(), ["opened", "ci-green", "review-clean", "conflict"])
        self.pr.update(mergeable=None); self.assertEqual(self.round(), [])
        self.pr.update(mergeable=True, draft=True); self.assertEqual(self.round(), ["conflict-gone"])
        self.pr.update(draft=False); facts = self.path("facts.json")
        for kind, want, who in (("hold", [], ""), ("yes", ["ready"], "agent")):
            with open(facts, "w") as f: json.dump({kind: {"7": "x"}}, f)
            self.assertEqual(self.round("--facts", facts), want)
        self.assertIn("ready to merge", self.run_tool("signals", "todo", "agent").stdout)

    def test_a_failed_round_writes_nothing(self):
        self.assertEqual(self.round(ok=False, **{f"{R}/issues/7/comments": "broken"}), [])
        self.assertFalse(os.path.exists(self.env["INBOX_LOG"]))

    def test_an_item_that_leaves_the_milestone_and_the_release(self):
        self.round(); self.stone = 0; self.release = {"draft": True}
        self.assertEqual(self.round(), ["left-milestone"])
        self.release = {"draft": False}; self.assertEqual(self.round(), ["released"])
        self.assertEqual(self.round(), [])

    def test_an_agent_reads_a_review_and_the_round_goes_on_with_its_verdict(self):
        self.ci("success"); self.review(f"DeepSeek review of {A[:8]}. Two remarks, see below."); self.round()
        line = self.next("--name", "review-new")
        self.assertIn("read it", line)
        self.assertEqual(self.run_tool("signals", "read", line.split()[3], "clean").returncode, 0)
        self.assertEqual(self.round(), ["ready"])                # not review-new again: it is the same comment
        self.assertEqual(self.round(), [])
        self.comments[0]["updated_at"] = "2026-12-24T10:40:00Z"                 # an edited comment must be read again
        self.assertEqual(self.round(), ["review-new", "not-ready"])
        self.comments[0]["body"] += "\nBlockers: 0"; self.assertEqual(self.round(), ["review-clean", "ready"])
        self.review(f"Claude Fable 5.2 review of {A[:8]}. See below."); self.assertEqual(self.round(), ["review-new", "not-ready"])
        self.comments.pop(); self.round()
        self.review(f"DeepSeek second review of {A[:8]}. One more remark.")
        self.comments[-1]["updated_at"] = "2026-12-24T10:50:00Z"
        self.assertEqual(self.round(), ["review-new", "not-ready"])
        self.assertEqual(self.run_tool("signals", "read", line.split()[3], "clean").returncode, 1)

    def test_a_review_is_wanted_once_all_else_is_done(self):
        ask = ("--ask", "Opus")
        self.assertEqual(self.round(*ask), ["opened"])
        self.ci("success"); self.assertEqual(self.round(*ask), ["ci-green", "review-wanted"])
        self.assertEqual(self.round(*ask), [])
        self.pr["head"]["sha"], self.runs = B, []
        self.assertEqual(self.round(*ask), ["pushed"]); self.assertEqual(self.next(), "")
        self.ci("success"); self.assertEqual(self.round(*ask), ["ci-green", "review-wanted"])
        self.assertIn(B, self.next("--name", "review-wanted", "--by", "Opus"))
        self.review(f"Claude Opus 5.6 review of {B[:8]}\nBlockers: 0"); self.assertEqual(self.round(*ask), ["review-clean"])
        self.assertEqual(self.run_tool("signals", "todo", "agent").stdout, "")

    def test_no_review_is_wanted_right_after_a_push_or_of_a_strangers_change_or_a_fourth_time(self):
        ask = ("--ask", "Opus"); self.ci("success", at="2026-12-24T11:30:00Z"); self.pr["author_association"] = "NONE"
        self.assertEqual(self.round(*ask), ["opened", "ci-green"])
        self.runs = []; self.ci("success"); self.assertEqual(self.round(*ask), [])
        self.pr["labels"] = [{"name": "claude-review"}]; self.assertEqual(self.round(*ask), ["review-wanted"])
        for i, want in enumerate((["review-wanted"], ["review-wanted"], [])):
            self.pr["head"]["sha"] = str(i) * 40; self.assertEqual(self.round(*ask), ["pushed", "ci-green"] + want)

    def test_ready_does_not_outlive_its_reasons(self):
        self.ci("success"); self.review(f"DeepSeek review of {A[:8]}\nBlockers: 0"); self.round()
        self.pr["mergeable"] = None; self.assertEqual(self.round(), [])           # GitHub still works it out
        self.ci("failure", number=2); self.assertEqual(self.round(), ["ci-red", "not-ready"])
        self.ci("success", number=3); self.pr["mergeable"] = True; self.assertEqual(self.round(), ["ci-green", "ready"])
        self.pr["head"]["sha"], self.pr["mergeable"], self.runs = B, None, []; self.assertEqual(self.round(), ["pushed", "not-ready"])
        self.pr["head"]["sha"], self.pr["mergeable"] = A, True; self.ci("success"); self.assertIn("ready", self.round())
        self.pr.update(state="closed", closed_at="2026-12-24T11:30:00Z"); self.round()
        self.assertNotIn("ready", json.loads(self.run_tool("signals", "state").stdout)["items"]["7"])

    def test_an_older_review_that_was_edited_is_the_newest_word(self):
        self.ci("success"); self.review(f"DeepSeek review of {A[:8]}\nBlockers: 0"); self.review(f"DeepSeek second review of {A[:8]}\nBlockers: 0")
        self.assertIn("ready", self.round())
        self.comments[0].update(body=f"DeepSeek review of {A[:8]}\nBlockers: 1", updated_at="2026-12-24T11:00:00Z")
        self.assertEqual(self.round(), ["review-blocker", "not-ready"])

    def test_odd_lines_do_not_stop_the_readers(self):
        self.ci("failure"); self.round(); job = self.run_tool("signals", "todo", "agent").stdout
        for kind, tail in (("claim", {"re": job.split()[3], "ttl_min": "60"}), ("claim", {"re": ["x"]}), ("ack", {"re": {}}),
                           ("fact", {"x-fu-signal": "review-wanted"}), ("fact", {"x-fu-signal": "ready", "pr": 7}), ("fact", {"x-fu-signal": ["a"]})):
            self.assertEqual(self.run_tool("inbox", "send", kind, "odd", "--json", json.dumps(tail)).returncode, 0)
        for cmd in ("todo", "agent"), ("state",), ("next", "agent"): self.assertEqual(self.run_tool("signals", *cmd).returncode, 0)
        self.assertEqual(self.run_tool("signals", "todo", "agent").stdout, job)

    def test_an_ack_does_not_hide_an_unread_review(self):
        self.review(f"Fable review of {A[:8]}. See below."); self.round(); line = self.run_tool("signals", "todo", "agent").stdout
        self.run_tool("inbox", "ack", line.split()[3]); self.assertEqual(self.run_tool("signals", "todo", "agent").stdout, line)

    def test_a_red_ci_in_between_does_not_make_a_second_paid_review(self):
        ask = ("--ask", "Opus"); self.ci("success"); self.round(*ask)
        self.assertIn("is wanted", self.next("--ttl", "1500"))
        self.ci("failure", number=2); self.assertEqual(self.round(*ask), ["ci-red"])
        self.ci("success", number=3); self.assertEqual(self.round(*ask), ["ci-green", "review-wanted"])
        self.assertEqual(self.next(), "")
        line = self.run_tool("signals", "todo", "agent").stdout
        self.run_tool("inbox", "ack", line.split()[3], "failed: too large")
        self.assertEqual(self.run_tool("signals", "todo", "agent").stdout, "")

    def test_a_line_is_taken_by_one_and_comes_back(self):
        self.ci("failure"); self.round()
        self.assertEqual(self.next("--name", "conflict"), "")
        line = self.next("--ttl", "30"); self.assertIn("CI failed", line)
        self.assertEqual(self.next(), "")
        self.assertEqual(self.run_tool("signals", "todo", "agent").stdout, line)       # still open, only taken
        self.assertEqual([t["taken"] for t in json.loads(self.run_tool("signals", "state").stdout)["todo"]], [True])
        self.assertEqual(self.next(SIGNALS_NOW="2026-12-24T12:31:00Z"), line)

    def test_the_reviewer_of_a_trailer(self):
        self.ci("success"); self.review(f"Review of {A[:8]}. Nothing found.\n\nPosted-by: Claude Sonnet 5.6\nReviewed-by: Claude Opus 5.6")
        self.assertEqual(self.round("--ask", "Opus"), ["opened", "ci-green", "review-new"])       # Opus has read it, none is wanted
        self.assertIn('"x-fu-by":"Opus"', self.next())

    def test_only_one_item(self):
        self.assertEqual(self.round("--only", "7"), ["opened"]); self.ci("failure")
        self.assertEqual(self.round("--only", "7"), ["ci-red"]); self.assertEqual(self.round(), [])
        self.assertEqual(self.round("--only", "7,8", **{f"{R}/issues/8": {"number": 8, "milestone": None, "state": "open"}}), [])
        self.stone = 0; self.assertEqual(self.round("--only", "7"), ["left-milestone"])

    def test_a_budget(self):
        say = lambda s: self.run_tool("signals", "budget", "review", s).stdout
        self.assertIn("limit is reached", say("out")); self.assertEqual(say("out"), "")
        self.assertIn("budget review", self.run_tool("signals", "todo", "maintainer").stdout)
        self.assertIn("money again", say("ok")); self.assertEqual(self.run_tool("signals", "todo", "maintainer").stdout, "")

    def test_an_ack_takes_a_signal_off_the_list(self):
        self.ci("failure"); self.round()
        line = self.run_tool("signals", "todo", "agent").stdout
        self.run_tool("inbox", "ack", line.split()[3], "fixed")
        self.assertEqual(self.run_tool("signals", "todo", "agent").stdout, "")


class Machines(Bus):
    def box(self, *args):
        r = self.run_tool("signals", "box", "lab", *args, INBOX_SENDER="lab@sh"); self.assertEqual(r.returncode, 0, r.stderr)
        return [json.loads(l[l.index(' {"') + 1:])["x-fu-signal"] for l in r.stdout.splitlines()]

    def test_lock_disk_and_jobs(self):
        root = self.path("root"); os.makedirs(root)
        def floor(n):
            with open(root + "/bench-root.json", "w") as f: json.dump({"floor": n}, f)
        def job(name, **j):
            os.makedirs(f"{root}/jobs/{name}/out", exist_ok=True)
            if j:
                with open(f"{root}/jobs/{name}/out/job.json", "w") as f: json.dump(j, f)
        floor("1K"); job("20261224T000000-1", exit=1, stopped=""); job("20261224T010000-1", exit=0, stopped="")
        self.assertEqual(self.box("--root", root), ["free", "job-done"])
        job("20261224T011000-1", exit=0, stopped=""); job("20261224T012000-1", exit=0, stopped="")
        self.assertEqual(self.box("--root", root), ["job-done", "job-done"])
        with open(self.env["INBOX_LOG"]) as f: ids = [l.split()[3] for l in f]
        self.assertEqual(len(set(ids)), len(ids))                                  # an answer to one is no answer to the other
        os.makedirs(self.path("lock")); job("20261224T020000-1")
        self.assertEqual(self.box("--root", root), ["busy"])
        self.assertEqual(self.box("--root", root), [])
        os.rmdir(self.path("lock"))
        self.assertEqual(self.box("--root", root), ["free", "job-failed"])       # killed: no lock and no result
        floor("9000T"); self.assertEqual(self.box("--root", root), ["disk-low"])
        floor("1K"); self.assertEqual(self.box("--root", root), ["disk-ok"])

    def test_a_host_name_is_no_role(self):
        self.assertNotEqual(self.run_tool("signals", "box", "box.example.org").returncode, 0)


@unittest.skipUnless(shutil.which("ssh-keygen"), "needs ssh-keygen")
class SignedLines(Bus):
    def setUp(self):
        super().setUp(); signers = []
        for who in ("lab", "alpine"):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", who, "-f", self.path(who)], check=True)
            with open(self.path(who + ".pub")) as f: signers.append(f'{who}@sh namespaces="fu-bus" {f.read()}')
        with open(self.path("signers"), "w") as f: f.writelines(signers)

    def line(self, who, key=None, text="free", tail='{"box":"lab"}'):
        log = self.path("remote.log")
        r = self.run_tool("inbox", "send", "fact", text, "--json", tail, INBOX_LOG=log, INBOX_SENDER=who + "@sh",
                          **({"INBOX_KEY": self.path(key)} if key else {}))
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(log) as f: return f.readlines()[-1]

    def take(self, text): return self.run_tool("inbox", "take", stdin=text, INBOX_SIGNERS=self.path("signers"))

    def test_a_signed_line_is_taken_once(self):
        good = self.line("lab", "lab")
        self.assertIn("took 1, refused 0", self.take(good).stdout)
        self.assertIn("took 0, refused 0", self.take(good).stdout)
        self.assertEqual(self.run_tool("inbox", "tail").stdout, good)

    def test_what_take_refuses(self):
        good = self.line("lab", "lab")
        for bad, why in ((self.line("lab"), "no signature"), (self.line("lab", "alpine"), "not from lab@sh"),
                         (good.replace(" free ", " busy "), "not from"), (good.replace("lab@sh", "alpine@sh"), "not from"),
                         (self.line("alpine", "alpine"), "speaks for another machine"), ("rm -rf\n", "not a bus line"),
                         (self.line("lab", "lab", tail='{"x-fu-signal":"ready","pr":7}'), "only for itself")):
            r = self.take(bad)
            self.assertEqual(r.returncode, 1); self.assertIn(why, r.stderr)
        self.assertFalse(os.path.exists(self.env["INBOX_LOG"]))

    def test_take_without_the_list_of_senders_is_a_usage_error(self):
        self.assertEqual(self.run_tool("inbox", "take", stdin=self.line("lab", "lab")).returncode, 2)


if __name__ == "__main__": unittest.main()
