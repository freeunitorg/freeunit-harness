# Agent roles

Briefs for work you are handing to somebody else — a subagent, a second
session, or yourself in two hours with no memory of this one. Each file is one
narrow job: what it is for, the brief shape that made it work, the output it
must return, and the specific ways that job has gone wrong on this project.

They are deliberately small. A single "reviewer" or "helper" brief produces a
report you then have to verify from scratch; six narrow ones produce reports
whose failure modes you already know.

Every failure named in this directory happened on FreeUnit, dated. Claims about
the *server source* belong in [`../docs/`](../docs/README.md) and
[`../skills/`](../docs/skills.md), where they are verified against the tree —
nothing here restates them.

## Pick a role

| Role | Hand it this | It returns |
|---|---|---|
| [`ci-watcher`](ci-watcher.md) | a run/PR that must reach a terminal state before anything else moves | one conclusion line and the failing jobs |
| [`adversarial-reviewer`](adversarial-reviewer.md) | a diff or a claim you *want* to be true | findings with `file:line`, plus what it could not verify |
| [`independent-verifier`](independent-verifier.md) | one specific claim somebody else already "verified" | the claim re-derived from the artifact, or contradicted |
| [`bug-hunter`](bug-hunter.md) | one slice of C source and one bug class, as one of many ([hunt skill](../skills/freeunit-hunt/SKILL.md)) | at most four candidates, not proven |
| [`bug-verifier`](bug-verifier.md) | the shortlist of a bug hunt | each candidate reproduced or disproved by a run, with a small patch and a test |
| [`release-orchestrator`](release-orchestrator.md) | a merge order to hold across many hours and several branch moves | the next exact command, for a human to run |
| [`remote-builder`](remote-builder.md) | a build, a codegen, or a test run that must happen off this laptop | the artifact, its provenance, and a fidelity check |
| [`bench-keeper`](bench-keeper.md) | a job for a shared bench host, or a host that runs out of disk | the job's own output, where the results are, and the disk budget |
| [`packaging-archaeologist`](packaging-archaeologist.md) | "which distros can build this, and until when" | a table where every cell cites a fetched source |

## Model and effort in Claude Code

Each role file sets `model` and `effort` in its `claude:` block, so a role runs at
the same level whatever the main session uses. After an edit run `make agents`.

| Role | Model | Effort |
|---|---|---|
| `ci-watcher`, `perf-runner` | haiku | medium |
| `remote-builder`, `packaging-archaeologist` | sonnet | medium |
| `independent-verifier` | sonnet | high |
| `adversarial-reviewer` | opus | high |
| `release-orchestrator` | opus | medium |

These values are a starting estimate, not a measurement of the roles. The
closest data is one run per level of Sonnet 5.6 on a review (2026-12-22): `high`
found an effect of the change that `medium` missed.

- A model or an effort given in the Agent call wins over the file. The Fable gate in
  [`../docs/review-pipeline.md`](../docs/review-pipeline.md) names Fable in the call.
- Keep `CLAUDE_CODE_EFFORT_LEVEL` unset: it overrides the effort of every agent.
- An agent with no `effort` on another model than the main session does not take
  the session's level.

Source: https://code.claude.com/docs/en/sub-agents, section "Choose an effort
level", read 2026-12-23.

## Run many agents at once

How to split a study or a fix over several agents. The dated facts are from one
session on 2026-12-26 with about 25 agents; one session is not a measurement.

**1. Put the context in a file, and keep the prompt short.** One shared brief on
disk holds the goal, the paths, the commit, the constraints of the server and the
shape of the report. Each prompt then only names the brief and its own slice. Write
into the brief what is known already, under "do not rediscover". An agent without it
reads the same files again: the reports of that day cost 90,000 to 170,000 tokens
each, and most of that was reading.

**2. Match the model to the job.**

| Job | Model |
|---|---|
| find sites, read history, survey other projects, one narrow question | haiku |
| propose solutions, trace a path over several files | sonnet |
| design, a prototype with measurements, review of concurrent C | opus or fable |
| verify the findings that matter, decide, write to GitHub | the main session |

**3. For a decision, give the same brief to two models that do not see each other.**
For #1273, haiku, sonnet and the main session found the same fix, which made it safe
to choose. Only sonnet named the two checks that the fix needed. New facts go to
both in the same words.

**4. Limit the report.** Ask for at most 350 to 600 words, worst finding first, with
`file:line`, and a mark on each claim: read, run, or guess. The report is all that
reaches the main session. Long data goes to a file, and the report names it.

**5. Test the worst finding yourself before you tell anybody.** Of nine haiku reports on
locks, one described a race that could not happen: both sides run on one engine
thread. One of the surveys gave a wrong scope for an Apache directive.

**6. A report that contradicts you is the valuable one.** The main session had written
in an issue that a stopped pipe reader stops the router. A haiku report on the history
said that the log is opened with `O_NONBLOCK`. A test took three minutes: the claim was
wrong, and the test led to a real defect (#1273). Run the test before you publish, not
after.

**7. One measurement at a time.** Agents share the CPUs. Give them one lock file
(`flock <file> <command>`), and tell every agent that does not measure: no builds, no
load.

**8. Save after each step.** The disk of a cloud session does not stay. Push the branch,
and put the results in an issue or in `freeunit-exp` in the same turn.

**9. A scout hands over, it does not collect.** The maintainer runs some sessions to
look for new areas, and a project session that builds. A finding of a scout is done
when the other session can start without the chat: an issue with the reproduction, the
place in the code, the options with one recommendation, and what is not known.

**10. Bring what was not asked for, in a form that costs little to refuse.** With each
result, name what the maintainer may have missed: a decision that the design depends on,
a risk, a cheaper way, the next place to look. Keep it short, worst first, with one
recommendation, and ask for one decision. On 2026-12-26 such a list for the access log
gave the default for a full buffer, and one more check of stderr gave #1273. Look and
measure without asking. Do not start other work, and do not widen a pull request,
without a yes.

**11. Split a risky fix: a soft one for the patch release, the full one for the next
minor.** Ask first whether the full fix changes what a working setup sees: a refused
value, a block where a call failed at once, a new limit. If not, make one pull request
to master with the milestone of the patch release. If it does, make two:

| | Soft fix | Full fix |
|---|---|---|
| Aim | less harm, or a warning that says what will change; no new failure | the correct behaviour |
| Base and milestone | master, milestone of the patch release (example: freeunitorg/freeunit#1244) | master, milestone of the next minor |
| Next step | the release session takes it into the release branch with `git cherry-pick -x` | stays in master |

- Code that only the old branch needs is never for master: its pull request has the
  release candidate branch as base (example: freeunitorg/freeunit#1258, a value that the
  old version accepted is accepted with a warning, and the next minor refuses it).
- A stored configuration must keep starting after an upgrade. Accept the old value, bring
  it to a safe one, and log a warning.
- The soft fix must not be in the way of the full one: the same place in the code, or a
  part of it. Each text links the other and #issue, and the soft one says what it does
  not fix.
- Do not push to the release candidate branch. Its session does the cherry-pick.

**12. One pull request, one commit.** It is easier to review, to cherry-pick and to
revert. Put a fix from a review into the commit with an amend and
`--force-with-lease`, and only on your own branch. Do not open a pull request against
another pull request; change its commit. Two fixes that have nothing in common are two
pull requests. Before each push run `tools/check-trailers.py` on the commit and look at
the exit code. `Co-Authored-By` names each model that wrote the code, and `Reviewed-by`
each model whose finding changed it.

## Rules that go in every brief

Seven sentences, verbatim, at the top of any brief. Each one is here because
leaving it out cost hours on 2026-08-28/29.

**1. Name the revision you read.** A long-lived server checkout sat ~40 commits
behind `origin/master` — its branch ref never advances, because the work happens
in worktrees — and two sessions reported facts that were true of the local
`master` ref and false of the remote. Brief: *"read
`origin/master` after `git fetch`, or an explicit SHA — never the local branch
ref."* Report: *"read at `<sha>`."* A finding that contradicts a known merge is
a stale-ref bug until proven otherwise.

**2. "Verified" must name the external fetch or the executed command.** A fact
that enters an agent through its briefing and comes back "cross-checked" against
a file derived from the same briefing has been verified against nothing — this
happened twice in one evening to the OpenSSL support dates before one live fetch
settled them. Accept *"verified by fetch of `<url>`"* or *"by running
`<command>`"*; reject a bare "verified". See
[`../skills/freeunit-verify/references/false-green.md`](../skills/freeunit-verify/references/false-green.md).

**3. A watch is something you finish, not something you start.** An agent asked
to watch a pipeline answered in seconds that "monitoring is running" and
stopped. Nothing was. Brief a watcher to *block* and to make its last line the
conclusion; "the workflow completed" is not a conclusion, "failure —
alpine-edge (gcc)" is.

**4. Every loop gets a deadline and a liveness check.** A poller ran for two
hours against a container that had died in the first minute; each iteration
succeeded at *asking*, so nothing ever looked wrong. No unbounded `while`, and
three consecutive failures to reach the target end the loop.

**5. Agents share one checkout — give each disjoint files and no git state.**
No commit, checkout, branch, stash or push. Have them return the lines or the
patch for you to apply. Anything that needs its own tree gets a worktree
([`../skills/freeunit-review/SKILL.md`](../skills/freeunit-review/SKILL.md)).

**6. End every report with what you could not verify.** A report with no such
section is not a clean report, it is an unlabelled one — and the unlabelled part
is where the next false claim comes from.

**7. Report a failure when it happens, then try to fix it.** A run that
breaks in its first minute and is reported in its final summary has wasted the
rest of the run, and the summary tends to soften it. Brief: *"state what you
expect before each step; the moment a step fails, a CI job goes red or an
assumption is false, report it with the quoted line, try the narrowest fix,
and re-run that step. After two failed attempts, stop and report."* See
[`../docs/style.md`](../docs/style.md), section "Approach".

## The tools these roles lean on

| Tool | One thing it checks |
|---|---|
| [`../tools/watch-run.sh`](../tools/watch-run.sh) | a workflow run reached a terminal state, and what it was |
| [`../tools/new-failures.sh`](../tools/new-failures.sh) | your change introduced no *new* failures a checker reports |
| [`../tools/mirror-check.sh`](../tools/mirror-check.sh) | a synced copy still has every committed file, writably |
| [`../tools/ci-cost.py`](../tools/ci-cost.py) | what a run cost, split into queue and execution |
| [`../tools/openapi-example-check.py`](../tools/openapi-example-check.py) | every committed OpenAPI example validates against its schema |

Each script's header comment is its documentation, including the failure it
exists to prevent.
