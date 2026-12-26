# Signals: fixed lines in place of model time

A script looks at pull requests and machines and writes a short line when something changed. A model wakes only for a line
that needs reading or judgement, and the maintainer only for a decision. The lines are messages of the bus
([agent-messages.md](agent-messages.md)), so there is no second protocol: a signal is a `fact` with fixed text and the
keys below in its json tail.

    2026-12-24T02:27:33Z watcher@sh fact 52d303 PR 1138: CI is green {"x-fu-signal":"ci-green","x-fu-who":"script","pr":1138,"sha":"<40 hex>"}

| Key | Meaning |
|---|---|
| `x-fu-signal` | the name, one of `tools/signals.json` |
| `x-fu-who` | who answers: `script`, `agent` or `maintainer` |
| `pr`, `issue`, `box`, `x-fu-release` | what it is about; `box` is a role, never a host name |
| `sha` | the head it is true for; on another head it says nothing |
| `x-fu-by` | the reviewer |
| `x-fu-comment`, `x-fu-at` | the id and the time of the comment that holds the review |
| `x-fu-budget` | the name of a spending limit |
| `x-fu-job` | the job of `tools/bench_slot.py` |

## Rules

- **Once.** A signal is written when the state of its topic changes. The log is the only memory, so a second round right
  after the first writes nothing.
- **A script never judges prose.** A review counts as clean only with a written `Blockers: 0`, from a member, for the head
  of now. Any other review of the head becomes `review-new`, for an agent.
- **Unknown is not green.** Runs that wait or were made less than three minutes ago give no signal. A cancelled run gives
  `ci-stuck`, unless the same workflow has another run of that head. When GitHub does not answer, the round writes nothing.
- **An unread review is not a clean one.** As long as one review of the head is `review-new`, there is no `ready`.
- **A signal is no permission.** `ready` says that the checks are done. The one who merges reads the pull request again.
- No title, comment or login goes into the log: strangers write those, and agents read the log.

## Use

```sh
export INBOX_SENDER=watcher@sh
tools/signals pr freeunitorg/freeunit 1.37.4 --candidate 1138 --gate DeepSeek    # one round
tools/signals box lab --root /srv/bench                                          # on a machine, one round
tools/signals todo agent                                                         # what waits for an agent now
tools/signals state                                                              # JSON for a page
```

One round over 16 pull requests takes about 60 requests and 6 seconds. That needs a read-only token: without one GitHub
allows 60 requests an hour.

## One queue

There is no queue beside the log. What waits is every signal without an answer, so a job cannot be in one list and missing
in another.

1. **Something happens.** A web hook only says where to look: `tools/signals pr <repo> <milestone> --only N`. The round reads
   GitHub itself. A lost, late or repeated event therefore does no harm, and the full round every few minutes finds what a
   hook missed.
2. **A script or a model takes a line.** `tools/signals next agent --name review-new --ttl 60` prints the oldest free line and
   writes a `claim` with its id. Two takers never get the same line. When the time is over without an answer, the line is
   free again.
3. **It answers.**

| Line | Who takes it | Answer |
|---|---|---|
| `review-new` | any model that can read a comment | `tools/signals read <id> clean` or `blocker`; the next round goes on with that verdict. An ack does not count here |
| `review-wanted` | the reviewer in `x-fu-by` (`--by`) | the review as a comment with the head and `Blockers: N`; the next round sees it. When it cannot: leave the claim to run out |
| `ci-red`, `ci-stuck`, `conflict`, `review-blocker` | a coding agent | a new commit or a new run changes the state; if neither is needed, `tools/inbox ack <id> "why"` |
| `job-done`, `job-failed` | an agent on that machine | `tools/inbox ack <id> "result"` |
| `ready`, `budget-out` | the maintainer | the merge; `tools/signals budget <name> ok` |

`review-wanted` comes only with `--ask REVIEWER`, once per head: CI is green, no conflict, no draft, no known blocker, no
hold, an hour without a push, and that reviewer has not reviewed this head. It comes at most three times for one pull
request, and for the pull request of a stranger only with the label `claude-review`. That is the moment for a review that
costs money. A new head, a red CI or a conflict takes it back. Whoever takes a line reads the pull request again before
spending, and takes it for as long as the answer can need (`--ttl 1500` for a batch of a day).

When the review cannot be shown, `tools/inbox ack <id> "no public result"` closes the line. A security finding goes to the
maintainer in private: no comment, no verdict and no word of it on the bus.

A receiver of web hooks needs no token and no right to start programs. It checks the signature, notes the number of the pull
request, and a round with a read-only token takes the noted numbers: `--only 1207,1188`.

## Several machines

Each machine keeps its own `run/inbox/bus.log`. One machine that is always on keeps the common one. Every machine signs
its lines with a key of its own and sends them there; sending the same lines twice does no harm.

```sh
# on a machine; the key stays there
ssh-keygen -t ed25519 -N '' -f run/inbox/key
INBOX_SENDER=lab@sh INBOX_KEY=run/inbox/key tools/signals box lab --root /srv/bench
grep x-fu-signal run/inbox/bus.log | tail -n 200 | ssh journal

# on the machine with the common log: one line per sender in INBOX_SIGNERS, no wildcards
lab@sh namespaces="fu-bus" ssh-ed25519 AAAA...
# and in authorized_keys of an own user, so that the key can do nothing else
restrict,command="INBOX_SIGNERS=/etc/fu-bus/signers INBOX_LOG=/var/lib/fu-bus/bus.log /opt/harness/tools/inbox take" ssh-ed25519 AAAA...
```

`take` refuses a line without a signature, with the signature of another sender, about another machine than the
sender's, about a pull request from anyone but `watcher`, or from the future. The signature covers the whole line. It proves which key wrote it, not that it is true.

`tools/relay` (pull request 40) stays for work between people and agents on public issues. The state of machines does not go there.

## Limits

- Polling. A machine that is off or cut off sends nothing, and nobody notices: a sign of life is not built yet.
- An old signed line that was removed from the common log would be taken again.
- `released` follows the GitHub release. The container images are not checked here.
- The findings of review bots that sit in review threads are not read.
