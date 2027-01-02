---
name: freeunit-review
description: >-
  Prepare or review a FreeUnit pull request: lint, C tests, review rules and review bots. Use when you are about to open a pull request, or you are reviewing someone else's.
---

# Skill: review

**Trigger:** you are about to open a pull request, or you are reviewing someone
else's.

This file is the core that every review needs. Read a part below only when the
diff touches its paths, so that a small review stays small.

## Start

1. Fix the range: the SHA of the head and of the base.
2. `git diff --name-only <base>...<head>` and pick the parts from the table.
3. Read the commit message as a list of claims to check, not as a summary.

| The diff touches | Read |
|---|---|
| `src/nxt_port*`, `src/nxt_*nncq.h`, `src/nxt_app_queue.h`, `src/nxt_unit*`, a header that `make install` copies, code that starts or stops a process | [`layout-and-ipc.md`](references/layout-and-ipc.md) |
| a platform `#if`, `auto/**`, a claim about a kernel or a libc | [`platforms.md`](references/platforms.md) |
| `*.sh`, a script in `tools/`, `.github/**` | [`scripts-and-ci.md`](references/scripts-and-ci.md) |
| `docs/unit-openapi.yaml`, `src/nxt_status.c` | [`openapi.md`](references/openapi.md) |

| The situation | Read |
|---|---|
| you open your own pull request | [`own-pull-request.md`](references/own-pull-request.md) |
| a second review round, a rebase, a stacked branch | [`rounds-and-stacks.md`](references/rounds-and-stacks.md) |
| a bot or another model reviewed, or you call `gh` | [`bots-and-gh.md`](references/bots-and-gh.md) |
| a claim about speed | [benchmark skill](../freeunit-benchmark/SKILL.md) |
| you start the DeepSeek reviewer (`dsh`) with the right to build and to post | [`deepseek-review-prompt.md`](references/deepseek-review-prompt.md) verbatim, then [`freeunit-review-primer.md`](references/freeunit-review-primer.md) |
| you want a cheap read-only DeepSeek review of one change | `tools/dsh-review <head>`: a packed context, stopped at an estimated price; `--full` for a large or risky change. Its header has the options and what was measured. A paid run |

A reviewer that did not work in this repository before reads the
[primer](references/freeunit-review-primer.md) first.

## Checklist for every C change

**Did you grep every caller of a signature you changed?** Including `src/test/`
and `fuzzing/` — PR CI does not compile the fuzz harnesses, so a shared parser
signature change can pass every check and still break the fuzz build
([build skill](../freeunit-build/SKILL.md)).

**Is the log format string in Unit's dialect?** `nxt_sprintf` is not `printf`.
The grammar is `%[0][width][u][x|X]<type>` — the hex `x`/`X` is a *modifier*
before a type character, not a conversion. Two-digit uppercase hex of an int is
`%02Xd`; plain `%02X` is an error. `-Werror` will not catch it; the clang-ast CI
leg will. Grep an existing usage before inventing one.

**Is new list-allocated memory zeroed?** `nxt_list_zero_add()`, not
`nxt_list_add()`. The failure shape is in
[`freeunit-test/references/failure-shapes.md`](../freeunit-test/references/failure-shapes.md), and
it will read as a race for days.

**Does the code use a path twice?** A path names a file only at the moment of
the call. When code creates, renames, `chmod()`s, `chown()`s or deletes a file,
a directory or a socket by its path, answer these questions:

- Who can write to the directory? If it can be another user, each call can act
  on a different file.
- Which mode and owner does the file have from its first moment? A `chmod()`
  after the create leaves a gap. Give the mode to the create call, or set
  `umask()` around it. The umask belongs to the whole process, not to the
  thread: set it only where no other thread can create a file in between.
- Can the change go through a descriptor of the file in place of the path? A
  call by path also needs an answer for a symbolic link and for a hard link.
  For a Unix socket it cannot: on Linux, `fchmod()` on the socket descriptor
  does not change the file that `bind()` made.
- Can another user guess a temporary name? Create it with `O_CREAT|O_EXCL`.
- Which error path leaves the file behind? Follow each exit after the create.

**Does the new test fail on the unpatched code?** Prove it in a worktree at the
base commit ([test skill](../freeunit-test/SKILL.md)).

**Does the undo follow the same path as the do?** A mount and its unmount, a
retain and its release: walk both with the same input.
[freeunit PR 1131](https://github.com/freeunitorg/freeunit/pull/1131): the mount
followed a link in the rootfs, the unmount refused it, and a host directory
stayed mounted.

**If it claims a performance change, where is the A/A noise floor?**
([benchmark skill](../freeunit-benchmark/SKILL.md)). A single A/B run is not the
answer — it takes a null gate, a run, and a `--swap` run crossed over
([`../freeunit-benchmark/references/release-ab.md`](../freeunit-benchmark/references/release-ab.md)).

**Did you run the validation you are about to quote?** A verification claim
from a subagent or a bot is a claim; re-run it — the negative half above all —
before it goes into a PR body or an issue comment
([`references/bots-and-gh.md`](references/bots-and-gh.md#trusting-a-bot-review)).

## Merge gate

Do not say that a pull request is ready to merge unless `tools/merge-ready <PR>`
answers YES: CI, Astra and dsh are clean on the same head, and no Codex finding
is open. WAITING is not ready, and a draft is always WAITING. After you check a
review against the code, post its line in the comment, above the trailers, with
the full head and the findings still open:

    Review-gate: dsh <40-hex head> 0/0/1

A finding leaves the count when it is fixed or disproved, and you say how. A
review that was refused or stopped gets no line. `opus` and `dot` may have a
line too: nobody has to ask them, but their open findings block. Only the maintainer may accept
an open finding. After that yes, add `Review-gate-waive: dsh <head> 1 <reason>`.
The tool's header has the rest.

## Report

For each finding give the severity, `file:line`, the sequence that reaches it,
the result, and how you know: reproduced, or traced in the code. Say if it is
new or older than the change. End with what you could not check. "Nothing found"
without that list is not a clean review (`agents/adversarial-reviewer.md`).
