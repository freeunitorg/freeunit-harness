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
- The date is the committer date on master, in UTC.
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
- The December labels were made by one model (Claude) from commit messages and
  pull requests. No second reader has checked them. The earlier labels came from
  model classifiers, so compare December with earlier months with care.
- The number of fixes shows how much was found and fixed. It does not show how
  many bugs the code has: a month with a bug hunt has more.
