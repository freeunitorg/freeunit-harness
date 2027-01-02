"""judge.py -- the arithmetic of tools/release-bench.py. Standard library only.

Rows come from host.py: one dict per measurement, with the keys pass, round, v
(a1 and a2 are two copies of the last release, b1 is the candidate), case, and
one key per metric.

For every case and round:
  A/B = b1 against the mean of a1 and a2, in percent (the question)
  A/A = a2 against a1, in percent (the noise)
Each gives a median and a distribution-free interval for it: the k-th smallest
and k-th largest value, with k the largest that keeps 95 percent coverage. No
normal distribution is assumed, and one bad round cannot move the interval.

A case on one host is
  slower   the A/B interval is above 0 and its median is above the limit
  clear    a slowdown of the limit or more is outside the A/B interval
  unclear  neither: the noise is too large to say, or the A/A pair itself
           differs by more than the limit
host.py measures every case that is not clear again, with twice the rounds.
Only the last pass of a case counts, so a slowdown must show twice.
"""
import math
import statistics as st

# The smallest slowdown worth stopping a release for, in percent, per metric.
# Taken from the 1.37.3 against 1.37.4 series of 2026-12-24 (20 cases, 12
# rounds, two hosts): the largest A/A median was 0.63 for instructions, 2.67 for
# CPU time and 2.52 for wall time.
LIMITS = {"instr": 1.0, "cpu_us": 3.0, "wall_us": 5.0}


def interval(values):
    """The median and its 95 percent interval from order statistics."""
    q = sorted(values)
    n = len(q)
    k, tail = 0, 0.0
    while k < n // 2:
        tail += math.comb(n, k) / 2 ** n
        if 2 * tail > 0.05:
            break
        k += 1
    if k == 0:  # fewer than 6 rounds: no 95 percent interval exists
        return st.median(q), -math.inf, math.inf
    return st.median(q), q[k - 1], q[n - k]


def judge_case(rows, metric, limit):
    """One case, one pass: the numbers and the state."""
    by = {(r["v"], r["round"]): r[metric] for r in rows}
    rounds = [r for r in sorted({r["round"] for r in rows})
              if all((v, r) in by for v in ("a1", "b1", "a2"))]
    if not rounds:
        return {"state": "unclear", "rounds": 0}
    ab, aa = [], []
    for r in rounds:
        a1, b1, a2 = (by[v, r] for v in ("a1", "b1", "a2"))
        ab.append(100 * (2 * b1 / (a1 + a2) - 1))
        aa.append(100 * (a2 / a1 - 1))
    med, low, high = interval(ab)
    noise, nlow, nhigh = interval(aa)
    if abs(noise) > limit and (nlow > 0 or nhigh < 0):
        state = "unclear"
    elif low > 0 and med > limit:
        state = "slower"
    elif high < limit:
        state = "clear"
    else:
        state = "unclear"
    return {"state": state, "rounds": len(rounds), "delta": med, "low": low,
            "high": high, "noise": noise}


def judge_host(rows, metric):
    """{case: result} from the last pass of each case.

    metric is the main one of the host: instructions, or CPU time without
    hardware counters. The others can only accuse: a stall costs wall time and
    no CPU, a cache miss costs CPU time and no instructions.
    """
    last = {}
    for r in rows:
        last[r["case"]] = max(r["pass"], last.get(r["case"], 0))
    out = {}
    for case, number in last.items():
        mine = [r for r in rows if r["case"] == case and r["pass"] == number]
        out[case] = {"metric": metric, **judge_case(mine, metric, LIMITS[metric])}
        for other in ("cpu_us", "wall_us"):
            if other == metric or out[case]["state"] == "slower":
                continue
            r = judge_case(mine, other, LIMITS[other])
            if r["state"] == "slower":
                out[case] = {"metric": other, **r}
    return out


def verdict(hosts, cases):
    """The answer over all hosts: ("yes"|"no"|"unknown", [reasons], [notes]).

    hosts: {role: {"metric", "rows", "errors", "restart", "crashes", "left"}}.
    A case is covered when one host clears it. A slowdown on one host is enough
    for "no", because an architecture can regress alone.
    """
    no, unknown, notes = [], [], []
    cleared = set()
    for role, h in hosts.items():
        for case, r in judge_host(h["rows"], h["metric"]).items():
            text = "%s on %s" % (case, role)
            if r["rounds"]:
                text += ": %s %+.1f%% [%+.1f, %+.1f]" % (
                    r["metric"], r["delta"], r["low"], r["high"])
            if r["state"] == "slower":
                no.append("slower: " + text)
            elif r["state"] == "clear":
                cleared.add(case)
                if r["low"] > 0:
                    notes.append("small but steady: " + text)
            else:
                notes.append("too noisy to say: " + text)
        failed = {}  # one line for each side and case
        for e in h["errors"]:
            failed.setdefault((e["case"], e["v"]), []).append(e["error"])
        for (case, v), errors in failed.items():
            # A case that fails on the last release too is a fault of the setup.
            alone = v == "b1" and not {(case, "a1"), (case, "a2")} & set(failed)
            (no if alone else unknown).append("failed: %s of %s on %s, %d times: %s" % (
                case, v, role, len(errors), errors[0]))
        for c in h["crashes"]:
            (no if c["v"] == "b1" else notes).append(
                "crash: %s on %s: %s" % (c["v"], role, c["line"]))
        for v in ("b1", "a1", "a2"):
            left = [x["line"] for x in h["left"] if x["v"] == v]
            if left:
                notes.append("left running after the stop: %s on %s, %d times: %s" % (
                    v, role, len(left), left[0]))
        for r in h["restart"]:
            if r["errors"]:
                (unknown if r["v"] == "b1" else notes).append(
                    "restart under load: %s on %s: %s" % (r["v"], role, r["errors"]))
        if not any(r["v"] == "b1" for r in h["restart"]):
            unknown.append("restart under load was not run on " + role)
    for case in cases:
        if case not in cleared and not any(n.startswith("slower: %s on" % case) for n in no):
            unknown.append("no host could clear " + case)
    if no:
        return "no", no + unknown, notes
    return ("unknown" if unknown else "yes"), unknown, notes


# ---- the soak -------------------------------------------------------------
# First guesses, not calibrated by runs of two equal builds yet.

SOAK_MIN_SECONDS = 600
SOAK_BAD_PERCENT = 0.1   # more requests lost than the base, in percent of all
SOAK_BAD_COUNT = 10      # and at least this many more
SOAK_GROWTH = {"rss_kb": (0.2, 8192), "shm_kb": (0.2, 8192), "fds": (0.0, 10)}


def level(samples, key):
    """The median of the last fifth of a run: where the value ended up."""
    tail = [s[key] for s in samples[-max(3, len(samples) // 5):] if key in s]
    return st.median(tail) if tail else None


def soak_host(r):
    """(answer, reasons, notes) for the soak of one host."""
    no, unknown, notes = [], [], []
    a, b = r["sides"].get("a1"), r["sides"].get("b1")
    if not a or not b:
        return "unknown", ["a side did not run"], notes
    crashed = [c for c in r["crashes"] if c["v"] == "b1"]
    if crashed:
        no.append("the candidate crashed: " + crashed[0]["line"][:160])
    if len(r["crashes"]) > len(crashed):
        notes.append("the base crashed %d times" % (len(r["crashes"]) - len(crashed)))
    if r["seconds"] < SOAK_MIN_SECONDS:
        unknown.append("shorter than %d minutes" % (SOAK_MIN_SECONDS // 60))
    share, lost = {}, {}
    for name, side in (("a1", a), ("b1", b)):
        lost[name] = sum(side["bad"].values())
        total = side["ok"] + lost[name]
        if not side["ok"]:
            unknown.append(name + " answered nothing")
        share[name] = 100 * lost[name] / total if total else 0
    if (share["b1"] - share["a1"] > SOAK_BAD_PERCENT
            and lost["b1"] - lost["a1"] >= SOAK_BAD_COUNT):
        no.append("the candidate lost %d requests (%.3f%%), the base %d (%.3f%%)" % (
            lost["b1"], share["b1"], lost["a1"], share["a1"]))
    if b["control"].get("errors", 0) > a["control"].get("errors", 0):
        no.append("the control API of the candidate failed %d times more often" % (
            b["control"]["errors"] - a["control"].get("errors", 0)))
    for key, (part, floor) in SOAK_GROWTH.items():
        base, new = level(a["samples"], key), level(b["samples"], key)
        if base is None or new is None:
            unknown.append("no sample of " + key)
        elif new - base > max(base * part, floor):
            no.append("the router of the candidate ends with %s %d, the base with %d" % (
                key, new, base))
    if r["left"]:
        notes.append("%d processes outlived their server" % len(r["left"]))
    if no:
        return "no", no + unknown, notes
    return ("unknown" if unknown else "yes"), unknown, notes


def soak_verdict(hosts):
    """One NO is a NO; a YES needs a YES of every host."""
    answers, reasons, notes = [], [], []
    for role, r in hosts.items():
        answer, why, more = soak_host(r)
        answers.append(answer)
        reasons += [f"{role}: {x}" for x in why]
        notes += [f"{role}: {x}" for x in more]
    answer = "no" if "no" in answers else "unknown" if "unknown" in answers or not answers else "yes"
    return answer, reasons, notes
