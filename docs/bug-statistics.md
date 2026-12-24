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
tools/bug-stats.py build -c $D/config.json -i $D/snapshot-2026-12-23.json -o /tmp/bug-tables
```

It prints 701 defects, 82 of them since 1 December 2026, all 82 on the release
candidate and none in open pull requests.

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
  month of the snapshot. It is in no other table. The `open_bugs` column gives
  another number: how many bugs the pull request says it fixes, or 0 when it is
  the alternative to another open pull request. After the merge only the commits
  count, and this column is not read.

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
| last commit in the snapshot | `93afde8f` | 2026-12-23 |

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
| `logic` | wrong result or protocol behaviour |
| `errorpath` | missing or wrong cleanup or check on an error or allocation-failure path, unchecked return value |
| `leak` | memory, descriptor or reference leak |
| `race` | concurrency, ordering, timer, process-death or lifecycle bug |
| `parsing` | malformed or unexpected input handled wrongly (HTTP, configuration JSON, headers) |
| `lifetime` | use after free, double free, dangling pointer, wrong ownership |
| `bounds` | buffer or integer overflow, out of range, off by one |
| `config` | configuration or API validation, or reconfiguration bug |
| `trust` | privilege, ownership, isolation or injection problem |

These are the definitions of the first classifier. They were recovered after the
December labels were made, so the December readers used a shorter text with the
same class names. The labels of the earlier history use the full text, in
[labelling-rules.md](bug-statistics/labelling-rules.md).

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
| `labelling-rules.md` | the instruction for a person or a model that labels commits |
| `reference-48.csv` | 48 commits labelled from their diffs by Claude Opus, to test a classifier |
| `reference-48-second.csv` | the same commits, labelled from their diffs by a group of Claude Haiku agents |
| `snapshot-2026-12-23.json` | what `fetch` saw on 23 December 2026 |

## The earlier history

The history from 2017 to release 1.37.3 has 619 defects. `history.csv` has the
totals. The label of each commit is in
[freeunit-kb](https://github.com/andypost/freeunit-kb), in
`data/bug-labels/commits.csv`.

`tools/bug-history.py` makes them:

```bash
tools/bug-history.py select -s src -o commits.jsonl
tools/bug-history.py batch -s src -i commits.jsonl -o batches
# label each file with labelling-rules.md, into labels/bNNN.csv
tools/bug-history.py join -i commits.jsonl -o commits.csv --model "NAME" labels/*.csv
tools/bug-history.py totals -l commits.csv
```

1. **Select.** Of the 3,977 commits without merges up to 1.37.3 that are on
   master, 1,759 have a word such as "fix", "leak" or "crash" in the message:
   1,161 of NGINX Unit and 598 of FreeUnit. This step gives the same commits
   each time. A fix without such a word is not counted.
2. **Label.** Claude Sonnet on medium effort read 37 files on 22 December 2026.
   Each file has up to 60 commits, with the message and up to 3,500 characters
   of the diff. The labels of a new run can differ a little.
3. **Count.** A fix with one of the nine classes above is a defect. Fixes of the
   build, the tests and the documentation are not. Two fixes were merged twice
   (`58ffa236` with `b78e5a48`, `7fb3bd49` with `449e6d4f`) and count once.

### New commits

The data file grows, and a commit is labelled once. `--skip` leaves out what the
file has, and `join` adds to the end:

```bash
tools/bug-history.py select -s src --release origin/master -o new.jsonl
tools/bug-history.py batch -s src -i new.jsonl --skip commits.csv -o batches
tools/bug-history.py decide -s src -i new.jsonl --skip commits.csv -o second.csv
tools/bug-history.py join -i new.jsonl -o commits.csv --model "NAME" \
    --second second.csv labels/*.csv
```

`decide` is an optional second reader and costs money. `join` prints the commits
on which the two differ: a stronger model or a person reads these again.

### How good the labels are

`score` compares labels with 48 commits (24 of each era) that Claude Opus
labelled from the full diffs. 15 of them are defects:

| Reader | Defects found | Correct | Same class | Same component |
|---|---|---|---|---|
| Claude Sonnet, medium, shortened diffs (`batch`) | 15 of 15 | 15 of 15 | 13 of 15 | 13 of 15 |
| Gemini Decision 2, diffs (`decide`) | 15 of 15 | 15 of 17 | 12 of 15 | 14 of 15 |
| Claude Haiku agents, full diffs | 14 of 15 | 14 of 16 | 11 of 14 | 13 of 14 |
| `gpt-5-mini`, messages only (`classify`) | 14 of 15 | 14 of 18 | 9 of 14 | not kept |

Two more checks of the Sonnet labels:

- 40 random commits were labelled again in another file. "Defect or not" was the
  same for 39. The class was the same for 14 of the 18 that both runs call a
  defect.
- Gemini Decision 2 read 150 random commits. "Defect or not" was the same for 143,
  and the class for 38 of 48.

So the number of defects is good to a few percent, and about one class label in
five can change with the reader. The reference is also the work of a model and can
be wrong.

### The first count

The first count, of 19 December 2026, gave 600 defects. It used the same 1,759
commits, `gpt-5-mini` with `classify`, and author dates. Its labels were on a
temporary machine and were lost. The keywords, the question and the 48 reference
labels were recovered from the log of that session.

## For the next release

1. Copy the directory. Set the start date, the branch, the candidate and the
   milestone in `config.json`.
2. Run `fetch`, then `build`, and label what `build` lists.
3. Let a second reader label the same commits without seeing the first labels.
   Compare, and settle each difference from the diff of the commit.
4. Commit the snapshot and the labels together. Publish the tables with the time
   of the snapshot.

## Limits

- A model labelled the earlier history, and nobody checked all of it. Whether a
  commit is a bug fix repeats well. The class is less certain, see "The earlier
  history".
- The labels of the first 61 commits of December, up to `0ae73b76`, were made by
  Claude from commit messages and pull requests. A second model, Gemini Decision 2, then labelled them with the
  definitions on this page. It found the same 30 bugs and one more (`b9a6ea0c`, a
  correction inside the same pull request). It gave the same class for 26 of the 30
  and the same component for 27. One label was corrected after that: `2c3c9b6d` is
  a leak. This shows that two readers agree on the text, not that each bug is real.
- The labels of the next 76 commits, `0d16765c` to `93afde8f`, were made by Claude
  Opus from the messages and then checked by the same model against the diffs,
  which were cut when long. No second model has read them yet. 52 are bug fixes.
  The most doubtful one is `7ac52943`: it is `internal`, because its pull request
  counts it as a part of the fix `d119246e`.
- The number of fixes shows how much was found and fixed. It does not show how
  many bugs the code has: a month with a bug hunt has more.
