# Your machine helps

*[По-русски](README.ru.md)*

Your computer can check FreeUnit for real. One command looks at what is
installed and offers the jobs that fit. This is a first trial with four jobs.

You need git to get this repository, Python 3.9 or newer, and one of the two: Java 11 or newer, or
[Docker](https://docs.docker.com/get-started/get-docker/).

```sh
git clone https://github.com/freeunitorg/freeunit-harness.git
cd freeunit-harness/quests/your-machine
./job
```

In Windows write `py job` in place of `./job`.

## The first job

```sh
./job run request-round-trip
```

FreeUnit passes a request to an application and brings the answer back. Several
programs do this at once, and their steps can mix in thousands of orders. The job
goes through all of them in a small model, 115,550 states, and checks that every
request gets its answer once. The model is written in
[TLA+](https://github.com/andypost/freeunit-model/tree/main/formal). It is a model
of the code, not the code itself.

It takes 10 to 60 seconds. The command shows what it will do and asks before it starts.

## Three more jobs

- `./job run old-bug` checks the model of an old version with a real bug in it. The checker
  must find the bug. So you see that the check can fail, and does not say "fine" to everything.
- `./job run three-requests` goes through a million states: three requests, one worker, and
  a signal that must not get lost. It takes 1 to 5 minutes.
- `./job run big-one` goes through 19 million states: two workers, two requests and all timers.
  It takes 10 to 40 minutes, 1.5 GB of memory and as much on the disk. Nobody but us has
  run it yet, so your result is worth something.

## Compare with a friend

The result is a small file in `results/`. It has a check number: the same job with
the same result gives the same number on any computer. Put two files side by side:

```sh
./job compare mine.json yours.json
```

The number shows that two results are equal. It does not prove who did the work:
anyone can copy a file. That is why a result counts only when another person repeats it.

## Send your result

You need an account on GitHub. Put your name there in place of `YOUR-NAME`:

```sh
./job send results/FILE.json --as YOUR-NAME
```

The command sends nothing. It shows what everybody will see, and prints a link. The link
opens GitHub with your file filled in. Choose "Commit changes", then "Propose changes",
then "Create pull request". GitHub makes a copy of the repository in your account for this.
It also puts your name and email into the change, as always;
[hide the email](https://github.com/settings/emails) first if you want.
A program checks the file, and a person accepts it, which can take a few days. When two people have
sent the same result, it is confirmed.

If the command says that this is NOT the result we published, run the job once more. If it
stays so, [tell us](https://github.com/freeunitorg/freeunit-harness/issues) and attach the file.

## What runs on your computer

- Only the jobs in [jobs.json](jobs.json). Each names an exact commit and the
  checksums of its files. A file with another checksum is not used.
- With Docker the job has no network and sees only its own files.
- With Java it is a normal program with your rights, without a container. To use
  Docker when you have both, add `--with docker`.
- A job has a limit of time and memory. By default it takes half of the processor
  threads; `--threads 1` takes less.
- `Ctrl+C` stops it.
- Nothing is sent by the command. The result file holds the system, the processor type and the
  time, and no name.

To remove everything, delete the folders `cache` and `results`. The Java image of
Docker stays until you remove it with `docker image rm`.
