# The register of checked claims

Does a sentence of the docs or of CHANGES still agree with the code? Somebody checks it, writes the answer in a report, and a
week later the next one checks it again. The register keeps the answer: the phrase, the line of code, the version, the verdict.

Every participant has a copy (`run/checked.log`). Copies are merged from time to time, in any order, and end up equal.

## A record

A record is a `fact` line of the bus ([agent-messages.md](agent-messages.md)), so `tools/inbox` signs it and carries it
between machines, and there is no second protocol. A record is never changed or deleted: a correction is a new record.

    2026-12-24T10:55:00Z checker@claude fact 1a2b3c Percentage of requests to trace. {"x-fu-check":"fails","x-fu-page":"docs:source/configuration/index.rst@d68f8bf","x-fu-code":"src/nxt_conf_validation.c:1761","x-fu-ref":"1.37.3","sha":"<40 hex>","x-fu-text":"if (!(sample_ratio >= 0 && sample_ratio <= 1)) {","x-fu-fix":"docs#81"}

| Key | Meaning |
|---|---|
| text of the line | the exact phrase, long enough to be on the page only once |
| `x-fu-check` | `holds`, `partly` (true, but it leaves out or adds something) or `fails` |
| `x-fu-page` | `<repo>:<path>@<commit>`, where the phrase was read |
| `x-fu-code` | file and line that decide it |
| `x-fu-text` | that line itself: numbers move, and `moved` looks for the text |
| `x-fu-ref`, `sha` | the version it was checked on and its commit; the verdict says nothing about another version |
| `x-fu-note`, `x-fu-fix` | why, and the pull request that corrects the text |
| `x-fu-found` | who said it first, `<bot>/<letter>`; the sender of the line is the one who checked |

## Whose word counts

Only the senders in `CHECKED_BY` settle a claim. The state of a claim for one version comes from the last word of each of them:

| State | When |
|---|---|
| `holds`, `partly`, `fails` | they agree |
| `disputed` | they do not; it stays so until one of them writes a new record |
| `reported` | only others spoke, for example a bot: not checked yet |

A sender name proves nothing by itself. For a copy from another machine set `INBOX_SIGNERS`; `merge` then takes only signed
lines ([signals.md](signals.md)). Without it, merge only files you wrote yourself.

## Use

```sh
export INBOX_SENDER=checker@claude
tools/checked add fails 'Percentage of requests to trace.' --page docs:source/configuration/index.rst@d68f8bf \
    --code src/nxt_conf_validation.c:1761 --ref 1.37.3 --src src --docs ../docs --fix docs#81
tools/checked list --todo              # reported and disputed
tools/checked merge other/checked.log  # also a whole bus log: other lines are skipped
tools/checked moved --ref 1.37.4       # after a release: what has no verdict for it yet
```

`add` refuses a phrase that is not on the page, or a line that is not in that version. It cannot see whether the line proves the
verdict: that is the work of the one who checks. `line there` in `moved` is a hint where to look, not a verdict.

No vulnerability, hang or crash goes into the register, not even as `reported`. Those go to the maintainer in private.
