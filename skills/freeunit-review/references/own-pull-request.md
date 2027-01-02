# Before you open your own pull request

```bash
make lint          # whitespace + convention gates
make ctest         # C unit tests
make test          # python suite
make ci-local      # the whole fast pipeline in the CI image
```

C style and commit format are in `docs/style.md` at the repository root.
Nothing in CI checks the commit subject, so that one is on you.

**What is actually in the commit?** `git show --stat HEAD` before pushing, not
`git status` before committing — `git add -A` sweeps up local agent state you
judged harmless under some earlier operation
([`bots-and-gh.md`](bots-and-gh.md#commands)).

**A fix of our own defect** carries `Fixes: <sha>` (the commit that brought
the defect) in its trailer block. `tools/regressions.py fixes -s <checkout>
origin/master..HEAD` checks the sha and prints a line for
`docs/regressions.tsv`, the journal of defects our own changes introduced.
Name in `guard` the check that now catches that kind of defect. Only a fixed,
public defect goes into the journal, and it does not say who wrote the change.

**Trailers:** `Co-Authored-By` for the model that wrote the code; `Reviewed-by`
only for a model whose finding changed the commit. Canonical spellings live in
`tools/reviewers.txt`; run `tools/check-trailers.py <commit>` before you push and
`tools/check-trailers.py -c comment.md` before you post a review. In a comment
no model line takes an address, and the trailers go last. The harness in
parentheses after the model is free text; only the model is checked. In a
comment the harness may hold an `@handle`, but `<...>` and an email-shaped
string still fail, and a Claude co-author in a commit still needs
`<noreply@anthropic.com>` or a `(claude X.Y.Z)` suffix.
