# fu-debugger: a debugging agent on the Claude Agent SDK

A program proves the bug, a model hunts it, the program proves the fix.

1. The program copies the tree at `ref`, without history, builds it and runs `check`.
   If the check passes, it stops with exit 3 and asks no model.
2. The model gets the symptom and the failing output, in a box: it can write only its copy, sees nothing else of the
   home, has no network from the shell and never holds the API key. Prompt cache TTL is 1 hour, because builds and
   long runs make pauses longer than 5 minutes.
3. The program applies the model's diff (without changes to tests) to a clean copy, builds it and runs `check`.
   Only this decides `fixed`. The report has the cause as the model tells it, the patch, turns, time, tokens and money.

## Software

| For | Needs |
|---|---|
| the program | Linux, Node 22.18 or later, `@anthropic-ai/claude-agent-sdk` (npm), `git`, `tar`, `bwrap` (bubblewrap), `socat`, an API key |
| the build and the check | a C compiler, `make`, the PCRE headers (`libpcre2-dev` on Ubuntu) |
| the hunt, when the model wants it | `gdb`, `strace`, `valgrind`, a compiler with ASan |

Each run's `report.json` adds `programs` (what the model's shell started) and `answer.missing` (what it wanted and did
not have). Nothing enforces an approved list yet.

## Use

    npm ci
    sh test.sh                                              # no key, no money
    node debug.ts cases/ipv6-trailing-colons.json --repo ~/unit --check-only
    ANTHROPIC_API_KEY=... node debug.ts cases/ipv6-trailing-colons.json --repo ~/unit --model haiku --effort low

Defaults: `haiku`, `low`, `--budget 0.50` (USD), `--turns 60`, `--minutes 60`, `--ttl 1h`.
Runs are in `~/.local/state/fu-debugger/runs/`: `report.json`, `fix.patch`, logs, every message.

## A new case

A JSON file: `name`, `ref`, `symptom`, `build`, `check` (exit 0 = the bug is gone), optional `overlay` and `protect`.
`judge` adds tests the model never sees, run on the clean copy.
`overlay` takes files from another ref: with it, a fixed bug becomes an exercise with a known answer (see `cases/`).

## Limits

- On Ubuntu with AppArmor's user namespace restriction a sandbox inside a sandbox is refused. `--one-box` then keeps
  only the SDK's sandbox: Read, Grep and Edit are held by the SDK's permissions alone. Run `ONE_BOX=1 sh test.sh` first.
- The check decides only what it checks: read the patch before you use it.  In the first trial one Haiku patch passed
  the test of `ipv6-trailing-colons` and still accepted a bad address; the case now has a `judge` line for it.
