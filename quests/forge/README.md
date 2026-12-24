# The forge

This branch holds the results of people who ran a job for FreeUnit on their own
computer. The jobs and the way to send a result are in
[quests/your-machine](https://github.com/freeunitorg/freeunit-harness/tree/main/quests/your-machine).

- One file for each person and job: `results/<job>/<GitHub name>.json`.
- A program checks each file, a person accepts it.
- A result is confirmed when two people have sent the same one. `tools/forge-check.py table`
  on `main` makes the list.
- To take your result back, open a pull request that says so, or write an issue. The history of
  git keeps the old file.
