"""sustain_rule and xmax_option, as in rank_rules.py (importable without running it)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules_snapshot"))
import rules  # noqa: E402


def xmax_option(core):
    from owlplanner import utils as u

    options = core._options()
    if "maxRothConversion" not in options:
        return float("inf")
    v = u.get_monetary_option(options, "maxRothConversion", -1)
    return float("inf") if v < 0 else float(v)


def sustain_rule(Rp, rates, rule, hi_mult=4.0, iters=12):
    lo = np.zeros(len(rates))
    hi = np.full(len(rates), hi_mult * Rp.P.need_real)
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        ok = rules.replay(Rp, rates, rule, need_real=mid)["success"]
        lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
    return lo
