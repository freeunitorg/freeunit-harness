---
name: freeunit-hunt
description: >-
  Hunt for bugs in the FreeUnit C source with many narrow agents: slices, classes, who reads, who proves, when to stop. Use when you plan a bug hunt over a file, a pull request or a release candidate.
---

# Skill: hunt

**Trigger:** you want to find unknown bugs in the server source, not to explain
one that you already see (that is the [debug skill](../freeunit-debug/SKILL.md)).

**The rule:** a candidate that nobody ran is not a bug. Reading finds candidates;
a run with a control decides.

## Before you start

Unfixed bugs stay private. Keep reports, patches and the shortlist out of public
issues, branches and pull requests until the maintainer has decided
([security skill](../freeunit-security/SKILL.md)). Set a token limit, and stop new
hunters at 80% of it: the rest pays for the proof.

## Steps

1. Pin a revision and build it once. Every agent reads the same tree.
2. Cut the source into slices of about 1000 lines, at function borders. For a
   pull request take only the slices that it touches.
3. For each slice list the functions around it: `file:lines name` of the functions
   that it calls in other files, and of their callers. Names and lines are enough,
   without the bodies. When the harness has `tools/unit-callees`, run its `index`
   once per commit (it needs clang), then `show src/nxt_port.c:600-710` for each
   slice. Without the tool, collect the list with `grep -n`.
4. Choose one class per slice, two for a slice full of shared state
   ([classes](references/classes.md)).
5. The roles named here are in `agents/`. Start one `bug-hunter` per slice and class, with
   Opus. Read the same slices again with Sonnet, which does not see the first reports.
6. Merge the reports. Drop repeats and known bugs. A candidate that two runs name
   goes first.
7. Give the shortlist to `bug-verifier` runs, up to
   six candidates of one subsystem each.
8. Let an `adversarial-reviewer` that did
   not write a patch try to break it. Fix what it finds.
9. Build all patches together. Run the C tests and the full pytest suite.
10. The maintainer chooses what ships. Then open a pull request, wait for green
    CI, and ask for the last outside review.

## Which model hunts

One run per cell, 13 known bugs that need code from two files, 2026-12-23. Every
hunter had the function list. V3 is the text in `agents/bug-hunter.md`; V1 is the
short `swarm-hunter` prompt of freeunit-exp pull request 198.

| Hunter | Found of 13 | Tokens per run |
|---|---|---|
| Opus 5.6, V3 | 11 | 200k |
| Sonnet 5.6, V3, two runs | 10 and 8 | 131k |
| two Sonnet and one Opus together | 12 | |
| Opus 5.6, V1 | 8 | |
| Sonnet 5.6, V1 | 5 | |
| Haiku 5.5, V1 | 5.5 | 115k |
| Haiku 5.5, V3 | 2 | |

- Two equal runs differ a lot, so read small differences as noise.
- V3 was written from the misses in seven of these tasks. On the six that were
  held back, Sonnet found 5 and 3 with V3 against 3 with V1, and Opus 6 against 5.
- Haiku does worse with the long prompt. Give it V1.
- The function list took Haiku from 2 to 5.5 and Sonnet from 4 to 5 with V1.
  Opus stayed at 8.
- False alarms on clean code were not measured in this series.

## When to stop

These limits come from one day of work, not from a measurement.

- A hunter stops at about 25 tool calls or four candidates.
- A verifier stops after two failed attempts to reproduce.
- A fix stops after three failed patches. Hand the finding over with its notes.
- The hunt stops when a round adds no reproduced bug that a normal request can
  cause.
- In the last two days before a release take only crashes, damaged responses,
  leaks under load and regressions.
