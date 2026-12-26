# Review: code for a platform that CI does not build

**Does the change reason about a platform CI does not build?** No pull request
builds macOS: `build-test-macos.yml` runs the C tests only after a push to
`master` or `1.37`, or by hand. FreeBSD and Solaris have no leg at all. So a
platform `#if` in a pull request is compiled by nobody and reviewed by nobody.
Two ways this has shipped from one PR (#291): a `static` helper defined
unguarded while both its call sites sat in the non-macOS arm
(`-Wunused-function` under `-Werror`, invisible here), and a test fixture gated
`NXT_CRED_USECMSG` — Linux *and* FreeBSD — whose whole premise was that the
credential is enforced but not attached, which is false where
`nxt_socket_msg_oob_init()` attaches `SCM_CREDS` itself. Check it mechanically
rather than by reading: force the arm (`sed 's/#if (NXT_MACOSX)/#if (1)/'`),
compile for real — `-fsyntax-only` does not emit `-Wunused-function` — and run
the *guard-removed* control first to confirm the check can fail at all.
Separately, a Linux kernel behaviour described as a general property is a
portability bug in a comment: say which platform you verified.
