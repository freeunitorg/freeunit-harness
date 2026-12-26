# Review rounds, rebases and stacked branches

**Fold review fixes into the commit they correct.** Amend or squash and
force-push with `--force-with-lease`; do not stack "address review comments"
commits. The history that merges should read as though the code was right the
first time. Do not rewrite a branch that has already been approved — land it,
then rebase whatever was stacked on it.

**After any large rebase, re-audit against invariants the base added.** A branch
can replay without a single conflict and still violate something the base
hardened while it was away; the conflict view will not show you this, because
there was no conflict. This is a recurring class of bug, not a theoretical one.

**In a stacked branch, propagate a base fix explicitly, fix by fix.** The
dependent branch's own reworked code can contain the same bug in a different
shape that no rebase will surface. Enumerate each fix from the base and account
for it by name.

**When a review round adds a mechanism rather than a local correction, check it
against every mechanism already added — in both orders.** A dedupe suppressing a
later escalation, a retry reissuing the wrong cancel: interaction bugs between
successive fixes are how a converging review round reopens.
