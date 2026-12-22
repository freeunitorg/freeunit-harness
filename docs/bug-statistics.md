# Bug statistics that another person can repeat

This page describes how to count the bugs of FreeUnit by month, class and
component, and how to get the same numbers twice. The tool is
`tools/bug-stats.py`. The files of the 1.37.4 release, in
[bug-statistics/](bug-statistics/), are the worked example.

The method has three parts:

1. **Snapshot.** `fetch` reads git and GitHub once and saves what it saw,
   with the commit ids and the time.
2. **Labels.** A person or a model reads each commit and writes one line: is it
   a bug fix, and if so, which class and component. This is the only part that
   needs judgement, so it is in a file that others can review.
3. **Tables.** `build` makes the CSV tables from the snapshot and the labels. It
   uses no network and no clock, so the same input gives the same bytes.

## Repeat the 1.37.4 numbers

This needs only Python:

```bash
D=docs/bug-statistics
tools/bug-stats.py build -c $D/config.json -i $D/snapshot-2026-12-22.json -o /tmp/bug-tables
```

It prints 630 defects, 30 of them since 1 December 2026, 30 on the release
candidate and 7 in open pull requests.

To take a new snapshot you also need `gh` with a login and a full clone of the
server. `fetch` adds objects to that clone and changes no branch:

```bash
tools/bug-stats.py fetch -s src -c $D/config.json -o /tmp/snapshot.json
```

`build` stops and lists every commit and pull request that has no label. Add the
lines, then run it again. The numbers of a new snapshot differ when master, the
candidate or the state of a pull request changed. Compare the `heads` of the two
snapshots first.

## What counts as a bug

- The unit is one commit on master that corrects a defect in the code that
  users run. A pull request with 18 such commits has 18 bugs.
- Merge commits are not read.
- These do not count: a change of a test, CI, documentation, a dependency or a
  log level; a change with no effect on behaviour; and a correction of a fix
  that is in the same pull request. The `reason` column gives the reason for a
  commit that looks like a fix but does not count.
- An open pull request that fixes a bug counts as one bug in progress, in the
  month of the snapshot. It is in no other table.

A backport is not a second bug. The tool only checks if the commit is on the
release branch, through the `(cherry picked from commit ...)` line that
`git cherry-pick -x` writes. A backport without that line is not seen. Name it in
the `other_way` column of the pull request.

## Where the periods start and end

Only commits on `master` count. All dates are committer dates in UTC, that is,
when the commit reached master. The author date can be much older.

| Boundary | Commit | Date |
|---|---|---|
| last commit before the fork | `76b39e92` | 2025-10-08 |
| first commit after the fork, start of the FreeUnit era | `d9ca7385` | 2026-04-03 |
| last commit of November 2026 | `f87172a9` | 2026-11-28 |
| first commit of December 2026 | `e3755a5a` | 2026-12-13 |
| first bug fix of December 2026 | `b4b1bc8a` | 2026-12-17 |
| last commit in the snapshot | `0ae73b76` | 2026-12-20 |

No commit reached master between the first two, so the months before April 2026
are empty because of the pause, not because of missing labels. Check it:

```bash
TZ=UTC git log --no-merges --reverse --since=2025-10-08 --until=2026-04-04 \
    --date=iso-local --format='%h %cd %s' origin/master
```

December is not the same as "since 1.37.3". That release was cut from the branch
`1.37`, and 25 commits of November on master came after the branch point. None of
them is a bug fix that 1.37.3 lacks: the fixes among them are either in 1.37.3 too,
or correct a feature or a test that 1.37 does not have, or update a dependency.

## Classes

Each fix has one class: the cause of the defect, not its effect.

| Class | Meaning |
|---|---|
| `logic` | the code does the wrong thing |
| `errorpath` | a failure is handled wrongly |
| `leak` | memory or a descriptor is not released |
| `race` | the result depends on the order of events |
| `parsing` | input is read wrongly |
| `lifetime` | memory is used after it was freed, or freed twice |
| `bounds` | a size or a limit is exceeded |
| `config` | a setting is checked or applied wrongly |
| `trust` | untrusted data or rights are not checked enough |

These definitions were written on 22 December 2026 from the class names. The
text that the classifier of the earlier history used was not found, so the
earlier totals may follow slightly different rules.

When two classes fit, take the more specific one, and take `logic` only when no
other class fits. A leak on a failure path is a `leak`.

Security is not a class. A vulnerability is counted under its cause, for example
`bounds` or `trust`. Do not add a label for an unpublished vulnerability: the
label files are public.

## Components

`http`, `router`, `port-ipc`, `libunit`, `process`, `conf-controller`,
`lang-module`, `tls`, `wasm` and `other`. A fix that touches several components
counts once, under the component that had the defect. In `pr-labels.csv`,
`several` marks a pull request whose commits have different labels.

## Files

| File | Content |
|---|---|
| `config.json` | repository, start date, release branch, candidate pull request, milestone number |
| `commit-labels.csv` | one line for each commit since the start date: kind, component, class, reason |
| `pr-labels.csv` | one line for each pull request: short title, kind, component, class, how the bug was found |
| `history.csv` | totals of the period before the start date |
| `snapshot-2026-12-22.json` | what `fetch` saw on 22 December 2026 |

## For the next release

1. Copy the directory. Set the start date, the branch, the candidate and the
   milestone in `config.json`.
2. Run `fetch`, then `build`, and label what `build` lists.
3. Let a second reader label the same commits without seeing the first labels.
   Compare, and settle each difference from the diff of the commit.
4. Commit the snapshot and the labels together. Publish the tables with the time
   of the snapshot.

## Limits

- `history.csv` has only totals: 600 defects in 1,759 commits, from 2017 to
  November 2026. The label of each commit is not in this repository, so that part
  can not be repeated from here.
- 1,759 is not every commit: master has 4,002 commits without merges up to the end
  of November 2026. How the 1,759 were chosen is not recorded.
- The earlier table had 2 fixes in "2025, FreeUnit". No FreeUnit commit reached
  master in 2025. The best match is `58ffa236` and `b78e5a48`, written on
  2025-12-06 and committed on 2026-04-04, so the 2 fixes are now in April 2026.
  They are the same patch: the first days of the fork were merged twice. April can
  therefore count some fixes twice.
- The December labels were made by Claude from commit messages and pull requests.
  A second model, Gemini Decision 2, then labelled the 61 commits with the
  definitions on this page. It found the same 30 bugs and one more (`b9a6ea0c`, a
  correction inside the same pull request). It gave the same class for 26 of the 30
  and the same component for 27. One label was corrected after that: `2c3c9b6d` is
  a leak. This shows that two readers agree on the text, not that each bug is real.
- The number of fixes shows how much was found and fixed. It does not show how
  many bugs the code has: a month with a bug hunt has more.
