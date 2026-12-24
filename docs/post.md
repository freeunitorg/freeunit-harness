# Letters between machines

`tools/post` brings a letter from one machine to another, with attachments, and proves that it arrived. A machine that takes part
is an office with a name, for example `fu-ops`. There can be any number of offices, and none of them is the centre.

It is no second bus. A letter is a line of the log of `tools/inbox` ([agent-messages.md](agent-messages.md)) with an address, a
signature is the signature of that line, and `tools/inbox ack` answers it. New are only the address, the attachments, the
receipts and the bundle.

## The envelope

It says nothing about the content, so a new kind of content needs no change here.

| Key | Meaning |
|---|---|
| time, sender, kind, id, title | the fields of every bus line |
| `x-fu-office`, `x-fu-for` | the offices it comes from and goes to |
| `to` | the name of the addressee there |
| `x-fu-type` | what is inside: `text`, `patch`, `log`, `register`, anything |
| `x-fu-cost-usd` | what the work in it cost, if known; leave it out if not |
| `x-fu-files` | name, size and SHA-256 of each attachment |
| `x-fu-receipt` | only in a receipt: SHA-256 of the line that arrived |

A long text is an attachment too. At most 8 files and 1 MiB in one letter, 64 MiB of attachments in one office (`POST_MAX`).

## Nothing is lost, nothing comes twice

- `pack OFFICE` puts every letter without a receipt into the bundle, every time. A lost bundle needs no care: the next one has it.
- `take` knows a letter by its whole line. It keeps the letter once, however often it comes, and writes one receipt.
- A receipt goes into every bundle for seven days. If it was lost for longer, the letter comes again and gets a new one.
- A letter whose attachment is missing or damaged, or that does not fit, is refused without a receipt. It stays with the sender.

`delivered` says that the office has the letter, not that somebody read it. The answer of the reader is an `ack` or a letter.

## Use

```sh
export POST_OFFICE=laptop INBOX_SENDER=checker@laptop INBOX_KEY=run/inbox/key INBOX_SIGNERS=run/inbox/signers
tools/post send hermes@fu-ops 'Please check this patch' --type patch --file fix.patch
tools/post pack fu-ops > bundle        # here
tools/post take < bundle               # there, and the same way back
tools/post sent                        # delivered or WAITING
tools/post box checker; tools/post save <id> <new directory>
```

A bundle is a text file, so ssh, a shared folder or a web form can carry it. Each office lists in `INBOX_SIGNERS` its partners, with
`post@<office>` for the receipts:

    post@fu-ops,hermes@fu-ops namespaces="fu-bus" ssh-ed25519 AAAA...

The register of checked claims ([checked.md](checked.md)) travels as an attachment: `send registrar@fu-ops register --type register
--file run/checked.log`, and there `save` and `tools/checked merge`.

## Limits

- Attachments are data from others. They are stored under their hash and never run or served. Look before you use one.
- A signature shows who wrote a letter. The content is not encrypted, and every reader of the log of an office can read it.
- A letter goes straight to its office. An office in between does not pass it on.
- Nothing runs by itself: somebody, or a cron job, must start `pack` and `take`.
- Attachments are never deleted here, and a letter that waits is only found in the present log: do not roll it before it is delivered.
