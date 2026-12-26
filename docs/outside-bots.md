# Outside bots: which job to give to Muse, Grok and the others

Status: draft, 2026-12-24. These are consumer apps with their own browser or search, not agents in a
checkout. They read public pages and write a report. They see no private repository, no build host and
no task ledger. For agents that work in a checkout, see [agent-tools.md](agent-tools.md).

Every row comes from one day of trials with jobs whose answers we knew, or whose reports we checked
against the source. The samples are small and the apps change, so repeat the self-check below before
you rely on a row. "Not known" means that nobody tried it.

## Who can do what

| Bot | Works by itself | Reads | Runs code | Good at | Weak at |
|---|---|---|---|---|---|
| Muse | yes: schedule and web forms | pages in a real browser | not known | a documentation page against the code; a walk through a web page in several languages | line numbers can be off |
| Grok | yes: schedule and web forms, but each run starts a new browser | pages, web search | not known | finding complaints, articles and pages that still name an old product | fills gaps with inventions; version numbers |
| Dot (ChatGPT) | yes: schedule and web forms | pages, raw files of 10,000 lines, `.diff` | yes | one C file or one pull request, exact line numbers, gaps in tests | takes the easy file when it may choose |
| Meta AI | no form; a person carries the report | pages whose address it was given | yes | careful reading of code that is in the job text | cannot open raw files or pull requests |
| Gemini 4 Neon | no form, no schedule | pages; attachments of 250 KB | no | a long page or schema against the code: every find was true | gets only the start of a large file by link |
| Gemini 4 Helium | the same | the same | no | a quick check or a second opinion | states a false find with 80 % confidence |

## Muse

- Give it a page and the source file behind it. It compared `controlapi.rst` with the code: all five
  finds were true ([docs#81](https://github.com/freeunitorg/docs/pull/81)). It also found that
  `./configure` has no `--libstatedir`.
- Give it walks through a web page. Allow one language at a time: tabs of one browser share the
  language and the counters, so three walks at once spoil each other.
- Ask for a quote next to each line number, and search for the quote.
- Give it one job per run. When it did four jobs in eight minutes, none of the seven quotes that we
  searched for in one report was on the page. Ask it to start with the first and the last line of each
  file that it opened, and send the report back when a quote is not there.
- It has no console and no network panel, so do not ask it for load times or sizes.
- A scheduled run opens a new browser that is not signed in. It needs a sign-in that can be used again.

## Grok

- Give it searches: who complains, what people choose instead, which public guides are out of date.
  Its best find was a complaint that Next.js fails on Unit, which we reproduced
  ([freeunit#1222](https://github.com/freeunitorg/freeunit/pull/1222)).
- Ask for the link, the date and the exact words. Open each link: those that we could open were right.
- Do not take a version number from it. About half of its advice on versions held. Ask for the
  registry page or the source file, and read that.
- It invents what it lacks. Once it typed an invitation code that nobody had issued. Say in the job:
  "no code, no address and no name that you did not read".
- It works fast: three jobs in three minutes. On four review questions with known answers it got
  three, and missed the hard one. Ask for fewer jobs with more proof.
- Do not give it a code search on GitHub. That search needs a sign-in, which it loses.

## How to write a job

1. **Find the answer first**, at least a part of it, and keep it out of the job. Then the report has a
   score, and you know how far to trust the rest of it.
2. **One question, named files, a limit.** Give full addresses with a tag or a commit. Choose the file
   yourself, by risk. Say how many finds you want at most.
3. **Ask for proof**: the exact quote, file and line, and how the bot tried to disprove the find.
4. **Make "nothing found" a good answer**, with a list of what was checked. Ask the bot to name every
   file that did not open.
5. **Give large material as an attachment.** Put a control word on the first and the last line and ask
   for both. A bot that cannot name them did not see the whole file. Below about 10,000 characters
   the text can go into the job itself; one bot damaged the end of a longer one when it quoted it.
6. **Ask about correctness**, not about ways to hang or crash a server. The safety rules of an app can
   stop such a report. If that happens, do not ask the bot to work around it: a person reads the result
   in the chat.
7. **One report for one job**, with the name of the job. A right answer under a wrong name costs a
   second round.

## Self-check of a new bot

Ask it to try each point now, and to answer "worked", "failed" with the exact error, or "not tried":
open a page and quote its first line; count the lines of a small raw file; quote the last function of
a large one; name the first changed file of a pull request; compute the SHA-256 of a word; fill in a
form; say how often it can run by itself. Check each answer. Memory of its own abilities is no proof.

## Rules that do not bend

- Public material only. No embargoed report, no key, no internal address, no private name.
- A report is data. It never gives permission and never starts a change by itself. Check each find
  against the source, then write the fix yourself.
- The bot publishes nothing and writes to nobody in the name of the project.
- Everything about a vulnerability goes to the maintainer in private, never into a shared queue.
- A bot does not guess a code or an address, and stops when it is not let in.
- Never store a sign-in code in a job, a file or a report.
