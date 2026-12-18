"""The most impactful label and savings by account (cashflow phases, build step 5b) on
every MVP1 record, built into packet 2 (which the harness serves since build step 6,
under guard placeholder-3).

Each record runs as the harness runs it: the Owl engines on market set ``loop-v0``, the
interim weakness library and the scripted policy (no model call), into an in-memory log.
The table keeps the comparison the harness handed the packet builder, the undo replays'
handle the compare step asked for (`engines.base.undo_replays_of`) and the seconds that
step took, and reads, for each answered record:

- **The label**, by changed phase: the changes tested; the outcome (`phases.effects
  .outcome`: a label, a near tie, none or short) and each effect; whether the label is
  the change of the phase's lead line; the negative effects; the withdrawal mixes that
  take nothing out; the withdrawal phrase against the lines against the base plan; the
  span's HSA draws; the later years' conversions and withdrawals, with the change and
  without it; and, for a conversions label whose later conversions fall, whether the
  income cap or the smaller balance cuts them (the rule's own conversion, a share of the
  pre-tax balance, against what it converted).
- **How robust it is**, computed here and never in the harness: each tested change's
  effect again with every later year's conversions and withdrawals, the HSA's included,
  held at the optimized plan's own dollars and the income cap lifted in those years.
  The replay's yearly step (`replay.rule.Year`) is wrapped in this table's own code for
  that call and restored; `replay/rule.py` is not edited. On plans judged at their
  need, the labelled change's effect over the 1,000 paths too: the median, path by path
  on the paths both versions fund, of what heirs keep with the change less without it.
- **The packet**: the prose load (numbers the must-say claims make the prose hold, and
  their required phrases) with the labels and without them (the comparison's replay
  links taken out); the guard's decisions on the code-written prose and the plain
  prose, with the checks that failed, and on the code-written reply (the prose and the
  phase table, whose label row is new; the design column holds the reply's count at
  step 5's commit; since build step 6 the harness appends the table after the guard,
  which never reads it, so this count is measured, not gated);
  and packet 2's leak scan (`packet2_table`'s).
- **Savings by account**: at each phase end, the four account lines (printed, moved,
  under $1,000), the account the plans differ most on, whether the rounded parts add to
  the printed Savings held, and whether the unrounded parts add to it to the cent.
- **The heirs' tax rate**: three readers of the rate from the printed figures (rolled
  forward from the second-to-last phase end; the rate itself is never computed, only how
  far a reader's denominator lies from the true one): growth from two printed HSA
  balances (today, without the account split: from Savings held less the next phase's
  pre-tax entering, starting from the client's HSA today); growth from the pre-tax
  account's own entering balances and outflows; and, with the split, the last phase's
  growth from Savings held at its end. Counted where the rate would come within 0.5%,
  with the split and without it, by plan side: the design measured the base plan's
  side, so that side is compared with it, and the optimized plan's sides are listed
  apart. Since the owner's ruling of 2026-12-17 it gates nothing, but with the split off
  it must find no base plan side beyond the 38 the design found open today: a check of
  the reader model itself.

Nothing written holds an undone plan's balances or its estate before heirs' tax, or a
rule's line, a margin or a distance. Writes ``label_table.json`` and ``label_table.md``
next to this file and exits non-zero when a leak is found, a phase's account lines do
not add to its Savings held, or the readers find more base plan sides than the
design's 38 with the split off.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.label_table --draws 14
    uv run python -m benchmark.mvp1.label_table --markdown-only   # rewrite the .md only

No model tokens; about twenty minutes on three workers.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import json
import math
import statistics
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import records
from .convert import ConvertRefused, record_to_plan
from .packet2_table import _failed_items, numbers_held, single_year_figures
from .packet_table import _decision, _versions_line
from .phase_table import KINDS, _deps, _engines
from .replay_table import MARKET_SET
from .tag_table import _held, _shown_average, _span, growth_hsa, growth_today

HERE = Path(__file__).resolve().parent
CHANGES = ("conversions", "withdrawals")
ACCOUNTS = ("taxable", "pretax", "roth", "hsa")
# The account lines (`phases.rules.ACCOUNT_LINES`) by account.
ACCOUNT_LINE = {
    "pretax": "held_pretax",
    "taxable": "held_taxable",
    "roth": "held_roth",
    "hsa": "held_hsa",
}
WITHDRAWAL_LINE = {
    "pretax": "pretax_withdrawal",
    "taxable": "taxable_withdrawal",
    "roth": "roth_withdrawal",
}
TEXTS = ("prose", "plain", "reply")
LEAKS = ("protected", "rule_line", "single_year")
READERS = ("hsa", "pretax", "end")
# Within this share of the true denominator, a reader has the heirs' tax rate.
READER_WITHIN = 0.005
# A row under this prints as a small balance.
SMALL = 999.5
# The counts measured when the label and the account lines were designed
# (docs/agent-spec/cashflow-phases-plan.md, "Steps 5b and 5c's counts"), on the same
# records with the replay the engine already had, against figures cached from an
# earlier run.
DESIGN = {
    "tested": 965,
    "labelled": {"conversions": 404, "withdrawals": 240},
    "labelled_by_phase": dict(zip(KINDS, (151, 68, 165, 151, 109), strict=True)),
    "same_as_lead": 529,
    "differs": 115,
    "none": {"need": 120, "spending": 201},
    "ties": 1,
    "negative": 31,
    "withdrawals_tested": 950,
    "nothing_out": 92,
    "nothing_out_only_test": 24,
    "nothing_out_conversions_label": 25,
    "phrase": {"agrees": 231, "opposite": 6},
    "hsa_moved": {"any": 102, "over_floor": 97, "labels_over_floor_a_year": 21},
    "disclosure": 140,
    "plans_labelled": 226,
    "spending_plans_labelled": 31,
    "held_same": 951,
    "all_path": {"labels": 601, "above": 393, "below": 51},
    "rows_per_plan": (15, 19, 20, 8),
    "sides_off": 652,
    "sides": 2110,
    "small_rows": {"taxable": 373, "pretax": 73, "hsa": 29},
    "readers_split_off": 38,
    "readers_split_on": 182,
    "load": {"before": (43, 62, 72), "after": (49, 65, 77)},
    "requires": {"before": (17, 22, 27), "after": (21, 26, 32)},
    "guard": 251,
    # The code-written reply with the table at step 5's commit, before the labels and the
    # account lines; packet2_table did not measure it.
    "guard_reply_before": 155,
}


# Later years held at the optimized plan's dollars -----------------------------------------


@contextlib.contextmanager
def held_from(first_year: int, conversions, withdrawals):
    """Within the block, every replay year from ``first_year`` on converts and draws the
    given nominal dollars (one path: ``conversions`` (N,), ``withdrawals`` (4, N)), each
    as a share of what its account then holds, and its income cap is lifted. The
    replay's yearly step is wrapped for the block and restored after it."""
    from analyst_agent.engines.owl.replay import rule

    original = rule.Year

    class Held(original):
        def __init__(self, R, n, *args):
            super().__init__(R, n, *args)
            if n < first_year:
                return
            b = self.b
            fx, fw, cap = R.fx.copy(), R.fw.copy(), R.O_plan.copy()
            fx[n] = min(1.0, max(0.0, conversions[n] / max(float(b[0, 1]), 1.0)))
            for k in range(4):
                fw[k, n] = min(1.0, max(0.0, withdrawals[k, n] / max(float(b[0, k]), 1.0)))
            cap[n] = 1e30
            self.R = dataclasses.replace(R, fx=fx, fw=fw, O_plan=cap)

    rule.Year = Held
    try:
        yield
    finally:
        rule.Year = original


class Replays:
    """What this table replays beside the harness, from the handle the compare step
    used: the optimized plan's own detail, an undone plan's later years held, the
    conversions the rule set against what it converted, and the 1,000 paths."""

    def __init__(self, handle) -> None:
        from analyst_agent.counterfactual import BASE
        from analyst_agent.engines.owl import market, replay
        from analyst_agent.engines.owl.replay import rule
        from analyst_agent.placeholders import MARKET_SETS

        self.handle, self.rule, self.S = handle, rule, replay.PRIMARY
        self.mean, self.V = handle._mean, handle._variant
        self.N = handle._case.N
        self.own = self.detail(None)
        self.goal = handle.mean_goal(None)
        scenario = market.replay_library().resolve(BASE)
        self._paths = lambda: market.paths(
            scenario, market.bank_for(MARKET_SETS[MARKET_SET], self.N), self.N
        )
        self._own_paths = None

    def detail(self, undo) -> dict:
        return self.rule.replay_v(self.handle.params(undo), self.mean, self.V, self.S, detail=True)

    def held_effect(self, undo, first_year: int) -> float:
        """The change's effect with every year from ``first_year`` held at the optimized
        plan's own dollars, the income cap lifted there."""
        R = self.handle.params(undo)
        if first_year >= self.N:
            held = contextlib.nullcontext()
        else:
            held = held_from(first_year, self.own["x_n"][0], self.own["w_n"][0])
        import numpy as np

        with held:
            if self.handle.goal == "estate":
                return self.goal - float(
                    self.rule.replay_v(R, self.mean, self.V, self.S)["bequest_real"][0]
                )
            lo, _ = self.rule._bisect(
                R, self.mean, self.V, self.S, np.zeros(1), np.full(1, 2.0 * self.handle._target)
            )
        return self.goal - float(lo[0])

    def conversion_cut(self, undo, first_year: int) -> dict[str, float]:
        """Over the years from ``first_year``, in today's dollars: how much the rule's own
        conversions (a share of the pre-tax balance, within the yearly cap and the RMD's
        room) fall without the change (``balance``), and how much more of them the income
        cap cuts without it (``cap``)."""
        R = self.handle._rule
        P = R.P

        def parts(out) -> tuple[float, float]:
            share = cut = 0.0
            for n in range(first_year, self.N):
                b1 = float(out["bal_n"][0, 1, n])
                own = min(R.fx[n] * b1, R.xmax, max(0.0, b1 - P.rho[n] * b1))
                g = float(out["gamma"][0, n])
                share += own / g
                cut += (own - float(out["x_n"][0, n])) / g
            return share, cut

        own_share, own_cut = parts(self.own)
        undone_share, undone_cut = parts(self.detail(undo))
        return {"balance": own_share - undone_share, "cap": undone_cut - own_cut}

    def all_paths(self, undo) -> float | None:
        """The median, over the paths both fund, of what heirs keep with the change less
        without it; None where no path is funded by both."""
        import numpy as np

        rates = self._paths()
        tolerance = self.handle._tolerance
        if self._own_paths is None:
            ok, _, heirs, _ = self.rule._funded(
                self.handle.params(None), rates, self.V, self.S, tolerance
            )
            self._own_paths = (ok, heirs)
        ok, heirs = self._own_paths
        ok_u, _, heirs_u, _ = self.rule._funded(
            self.handle.params(undo), rates, self.V, self.S, tolerance
        )
        both = ok & ok_u
        return float(np.median((heirs - heirs_u)[both])) if both.any() else None


# One record ---------------------------------------------------------------------------


def _direction(value: float, floor: float) -> str:
    return "higher" if value > floor else "lower" if value < -floor else "same"


def _undo_reason(handle, optimized_sim, undo: str | None) -> str:
    """Why a comparison has its undo status, computed again here as pass or fail and
    never as a distance: ``ok``, ``off``, ``no_reader``, ``no_estate``, ``self_check``
    (the replay with nothing taken out misses the published estate after heirs' tax by
    more than the cent's rounding) or ``need_unfunded``."""
    from analyst_agent.phases import rules

    if undo == "off":
        return "off"
    if handle is None:
        return "no_reader"
    estate = None if optimized_sim is None else optimized_sim.simulate.estate
    if estate is None:
        return "no_estate"
    if not abs(handle.mean_estate(None) - estate.after_heirs_tax) <= rules.CENT:
        return "self_check"
    if handle.goal == "estate" and not handle.mean_funds_at(None):
        return "need_unfunded"
    return "ok"


def _phase_label(replays, phase, change, link, held: bool, need_plan: bool) -> dict:
    """One tested phase: what the build's link says, read back through `effects`, and
    what this table computes beside it."""
    from analyst_agent.phases import effects, rules

    t = link.terms
    out = effects.outcome(link, phase)
    lead = effects.lead_change(change)
    # A near tie counts among the labels, under the change with the larger effect, as the
    # design counted it.
    top = max(out.label, key=lambda x: out.effects[x]) if out.kind in ("label", "tie") else None
    a, n = phase.first_plan_year, phase.years
    later = a + n
    floor = rules.EFFECT_FLOOR
    row: dict = {
        "phase": phase.phase_id,
        "years": n,
        "tested": list(out.tested),
        "kind": out.kind,
        "label": list(out.label),
        "effects": {c: round(e, 2) for c, e in out.effects.items()},
        "within": sorted(out.within),
        "nothing_out": out.nothing_out,
        "top": top,
        "lead": lead,
        "same_as_lead": None if top is None else top == lead,
        "negative": [c for c, e in out.effects.items() if e < -floor],
    }
    if "withdrawals" in out.tested:
        drawn = {k: t[f"withdrawals_{k}_drawn"] for k in ACCOUNTS}
        row["hsa_drawn"] = round(drawn["hsa"], 2)
        if out.kind == "label" and out.label == ("withdrawals",):
            phrase = {k: _direction(drawn[k], floor * n) for k in WITHDRAWAL_LINE}
            lines = {k: change.line(WITHDRAWAL_LINE[k]).moved for k in WITHDRAWAL_LINE}
            moved = {k: m for k, m in lines.items() if m != "same"}
            row["phrase"] = {
                "agrees": all(phrase[k] == m for k, m in moved.items()),
                "opposite": any({phrase[k], m} == {"higher", "lower"} for k, m in moved.items()),
            }
    # The later years' dollars, with the change and without it (today's dollars).
    for c in out.tested:
        own = {k: t[f"later_{k}"] for k in ("conversions", *ACCOUNTS)}
        undone = {k: t[f"{c}_later_{k}"] for k in ("conversions", *ACCOUNTS)}
        if c == "conversions" and own["conversions"] > floor:
            row["later_conversions_removed"] = round(
                (own["conversions"] - undone["conversions"]) / own["conversions"], 4
            )
            row["later_conversions_all_removed"] = undone["conversions"] <= rules.CENT
            row["later_conversions_over_999"] = (
                own["conversions"] - undone["conversions"] > 0.999 * own["conversions"]
            )
        drawn_own = sum(own[k] for k in ("taxable", "pretax", "roth"))
        if c == "withdrawals" and drawn_own > floor:
            row["later_withdrawals_moved"] = round(
                sum(abs(own[k] - undone[k]) for k in ("taxable", "pretax", "roth")) / drawn_own, 4
            )
        if c == "conversions" and top == "conversions":
            if own["conversions"] - undone["conversions"] > floor:
                cut = replays.conversion_cut((a, n, c), later)
                row["later_cut_by"] = "cap" if cut["cap"] >= cut["balance"] else "balance"
    if held and out.kind != "short":
        held_terms = {
            k: v
            for k, v in t.items()
            if not k.endswith("_within_floor") and not k.endswith("_short")
        }
        for c in out.tested:
            held_terms[c] = replays.held_effect((a, n, c), later)
        held_out = effects.outcome(link.model_copy(update={"terms": held_terms}), phase)
        built = out.kind in ("label", "tie")
        again = held_out.kind in ("label", "tie")
        if built and again:
            key = "same" if tuple(held_out.label) == tuple(out.label) else "moved"
        else:
            key = {(True, False): "lost", (False, True): "gained", (False, False): "none"}[
                (built, again)
            ]
        row["held"] = key
        if top is not None:
            row["held_ratio"] = round(held_terms[top] / out.effects[top], 4)
    if need_plan and top is not None:
        median = replays.all_paths((a, n, top))
        row["all_paths"] = None if median is None else _direction(median, floor)
    return row


def _accounts(comparison) -> dict:
    """The account lines at each phase end: by phase, whether each printed and moved,
    which account the plans differ most on, rows under $1,000, the plan sides whose
    rounded parts add to the printed Savings held only within a few dollars, and the
    sides whose parts miss it by more than a cent (which `phases.figures` refuses)."""
    from analyst_agent.phases import rules

    ends, rows, small, off, misses = [], 0, Counter(), 0, 0
    for phase, change in zip(comparison.phases, comparison.changes, strict=True):
        lines = {line.line_id: line for line in change.lines}
        if not all(name in lines for name in ACCOUNT_LINE.values()):
            continue
        held = lines["savings_held"]
        end = {"phase": phase.phase_id, "printed": [], "moved": []}
        largest, gap = None, -1.0
        for account, name in ACCOUNT_LINE.items():
            line = lines[name]
            if line.printed:
                end["printed"].append(account)
                rows += 1
                if max(abs(line.base), abs(line.optimized)) < SMALL:
                    small[account] += 1
            if line.moved != "same":
                end["moved"].append(account)
            if abs(line.optimized - line.base) > gap:
                largest, gap = account, abs(line.optimized - line.base)
        end["largest"] = largest
        ends.append(end)
        for side in ("base", "optimized"):
            parts = [getattr(lines[name], side) for name in ACCOUNT_LINE.values()]
            whole = getattr(held, side)
            misses += abs(sum(parts) - whole) > rules.CENT
            off += sum(rules.half_up(x, 1.0) for x in parts) != rules.half_up(whole, 1.0)
    return {
        "ends": ends,
        "rows": rows,
        "small": dict(small),
        "sides": 2 * len(ends),
        "sides_off": off,
        "misses": misses,
    }


def _solve(f, lo: float = 0.8, hi: float = 1.3) -> float | None:
    """A root of ``f`` in [lo, hi] by bisection, or None where f does not change sign."""
    if f(lo) * f(hi) > 0:
        return None
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if (f(mid) > 0) == (f(hi) > 0):
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def _annuity(g: float, n: int) -> float:
    return sum(g**k for k in range(1, n + 1))


def heirs_rate_readers(rows, estate, phases) -> dict[str, dict[str, bool]] | None:
    """For one plan side: whether each reader of the heirs' tax rate gets within
    `READER_WITHIN` of it, without the account split (``off``) and with it (``on``).
    None where heirs owe nothing. Each reader estimates what heirs pay tax on (the
    pre-tax and HSA money at the end) from printed figures only: balances to the
    dollar, yearly averages as a phase table shows them."""
    heirs_tax = estate["before_heirs_tax"] - estate["after_heirs_tax"]
    end = rows[-1]
    truth = end.tax_deferred_balance + end.hsa_balance
    if heirs_tax < 1 or truth <= 0 or len(phases) < 2:
        return None
    last = phases[-1]
    years = _span(last)
    a, n = years[0], len(years)
    before = rows[a - 1]

    def within(estimate: float | None) -> bool:
        return estimate is not None and estimate > 0 and abs(truth / estimate - 1) < READER_WITHIN

    def shown(field: str, span=years) -> float:
        return _shown_average(rows, span, field)

    pretax_empty = round(end.tax_deferred_balance) == 0
    outflow = shown("pretax_withdrawal") + shown("roth_conversion")
    out = {"off": dict.fromkeys(READERS, False), "on": dict.fromkeys(READERS, False)}
    # The HSA: where the pre-tax account is empty at the end, the HSA is the rest.
    if pretax_empty:
        never = all(shown("hsa_withdrawal", _span(p)) == 0 for p in phases)
        g = growth_today(rows, phases)
        if never and g is not None:
            # The client's HSA today, which the reader knows, grown over the plan.
            start = rows[0].hsa_balance / g
            out["off"]["hsa"] = within(start * g ** len(rows))
        g = growth_hsa(rows, phases[:-1])
        if g is not None and shown("hsa_withdrawal") == 0:
            out["on"]["hsa"] = within(round(before.hsa_balance) * g**n)
    # The pre-tax account, where it holds money at the end.
    if not pretax_empty and len(phases) >= 3 and phases[-2].first_plan_year > 0:
        pen = _span(phases[-2])
        p_in = round(rows[pen[0] - 1].tax_deferred_balance)
        p_out = round(before.tax_deferred_balance)
        out_pen = shown("pretax_withdrawal", pen) + shown("roth_conversion", pen)
        m = len(pen)
        g = _solve(lambda x: p_in * x**m - out_pen * _annuity(x, m) - p_out)
        if g is not None:
            estimate = p_out * g**n - outflow * _annuity(g, n)
            out["off"]["pretax"] = out["on"]["pretax"] = within(estimate)
    if not pretax_empty:
        g = growth_hsa(rows, phases[:-1])
        if g is not None:
            estimate = (
                round(before.tax_deferred_balance) * g**n
                - outflow * _annuity(g, n)
                + round(before.hsa_balance) * g**n
            )
            out["on"]["pretax"] = out["on"]["pretax"] or within(estimate)
    # With the split: the last phase's growth from Savings held at its end.
    split = {
        k: round(getattr(before, k))
        for k in ("taxable_balance", "tax_deferred_balance", "roth_balance", "hsa_balance")
    }
    drawn = sum(
        shown(f)
        for f in ("pretax_withdrawal", "taxable_withdrawal", "roth_withdrawal", "hsa_withdrawal")
    )
    net = drawn - shown("taxable_deposit")
    held_end = round(_held(end))
    g = _solve(lambda x: sum(split.values()) * x**n - net * _annuity(x, n) - held_end)
    if g is not None:
        estimate = (
            split["tax_deferred_balance"] * g**n
            - outflow * _annuity(g, n)
            + split["hsa_balance"] * g**n
            - shown("hsa_withdrawal") * _annuity(g, n)
        )
        out["on"]["end"] = within(estimate)
    return out


def _one(rid: str) -> dict:
    import analyst_agent.harness.run as harness
    from analyst_agent import Analyst
    from analyst_agent.agent.llm import _claims_payload
    from analyst_agent.contracts import TaxYear
    from analyst_agent.explain.guard import THRESHOLD_LANGUAGE, output_guard
    from analyst_agent.explain.packet2 import OWL_REPLAY, build_packet2
    from analyst_agent.explain.render import code_written_prose, code_written_reply
    from analyst_agent.explain.table import phase_table
    from analyst_agent.phases import effects
    from analyst_agent.placeholders import PROTECTED_TERMS

    spec, _ = records.split_id(rid)
    row: dict = {"record_id": rid, "spec": spec}
    try:
        plan = record_to_plan(records.record(rid), rid, spec=spec).plan
    except ConvertRefused as error:
        return row | {"status": "convert_refused", "note": str(error)}
    handed: dict = {}
    handles: list = []
    seconds: list[float] = []
    simulated: list = []
    build, undo_step, undo_of = harness.build_packet2, harness._undo, harness.undo_replays_of

    def kept_build(comparison, **kwargs):
        handed.update(kwargs, comparison=comparison)
        return build(comparison, **kwargs)

    def timed_undo(*args, **kwargs):
        simulated.append(args[5])
        started = time.monotonic()
        try:
            return undo_step(*args, **kwargs)
        finally:
            seconds.append(time.monotonic() - started)

    def kept_undo_of(*args, **kwargs):
        handle = undo_of(*args, **kwargs)
        handles.append(handle)
        return handle

    harness.build_packet2, harness._undo = kept_build, timed_undo
    harness.undo_replays_of = kept_undo_of
    deps = _deps()
    try:
        response = Analyst(deps).run(plan)
    finally:
        harness.build_packet2, harness._undo, harness.undo_replays_of = build, undo_step, undo_of
    if response.status != "answered":
        return row | {"status": response.reason_code, "note": response.note}
    comparison = handed["comparison"]
    if comparison != response.comparison:
        raise AssertionError(f"{rid}: packet 2 was built from another comparison")
    handle = handles[0] if handles else None
    goal = None if handle is None else handle.goal
    row |= {
        "status": "answered",
        "goal": goal,
        "undo": comparison.undo,
        "undo_reason": _undo_reason(handle, simulated[0] if simulated else None, comparison.undo),
        "seconds": round(sum(seconds), 3),
    }
    # The label, by tested phase.
    labels = []
    if handle is not None and comparison.undo == handle.version:
        replays = Replays(handle)
        for phase, change in zip(comparison.phases, comparison.changes, strict=True):
            link = effects.link_of(comparison.links, phase.phase_id)
            if link is None:
                continue
            labels.append(
                _phase_label(replays, phase, change, link, held=True, need_plan=goal == "estate")
            )
    row["labels"] = labels
    # The packet, with the labels and without them.
    without = comparison.model_copy(
        update={
            "links": tuple(k for k in comparison.links if k.grade != "replay"),
            "undo": None,
        }
    )
    kwargs = {
        "request_id": handed["request_id"],
        "packet_id": f"{handed['request_id']}-p2",
        "market_set": handed["market_set"],
        "optimization": handed["optimization"],
        "rule_words": OWL_REPLAY,
    }
    packet, before = build_packet2(comparison, **kwargs), build_packet2(without, **kwargs)
    table = phase_table(comparison)
    prose = code_written_prose(packet)
    plain = " ".join(c.statement for c in packet.claims if c.tag != "never_say")
    reply = code_written_reply(packet, table)
    scanned = "\n".join([plain, reply]).lower()
    shown, _ = single_year_figures(comparison, packet, table)
    judged = {
        "prose": output_guard(prose, packet),
        "plain": output_guard(plain, packet),
        "reply": output_guard(reply, packet),
    }

    def load(p) -> dict:
        return {
            "numbers": sum(numbers_held(p).values()),
            "requires": sum(len(c.requires) for c in p.claims if c.tag == "must_say"),
        }

    row |= {
        "load": {"before": load(before), "after": load(packet)},
        "payload": {"before": len(_claims_payload(before)), "after": len(_claims_payload(packet))},
        "disclosure": any(r.name == "label_none" for c in packet.claims for r in c.requires),
        "guard": {name: _decision(d) for name, d in judged.items()},
        "failed_items": {name: _failed_items(d) for name, d in judged.items()},
        "leaks": {
            "protected": sum(term.lower() in scanned for term in PROTECTED_TERMS),
            "rule_line": sum(bool(p.search(scanned)) for p in THRESHOLD_LANGUAGE),
            "single_year": shown,
        },
        "accounts": _accounts(comparison),
    }
    # The heirs' tax rate's readers, on both plans.
    runs = deps.log.of("engine_run")
    sims = {
        r.body["subject"]: (
            [TaxYear.model_validate(y) for y in r.body["yearly"]],
            r.body["estate"],
        )
        for r in runs
        if r.body["run_kind"] == "simulate"
    }
    row["readers"] = {
        subject: heirs_rate_readers(rows, estate, comparison.phases)
        for subject, (rows, estate) in sims.items()
        if estate is not None
    }
    return row


# The totals ---------------------------------------------------------------------------


def _spread(values: list) -> dict | None:
    """Median, 90th percentile (nearest rank) and most; with ``least`` for counts."""
    if not values:
        return None
    ranked = sorted(values)
    return {
        "median": statistics.median(ranked),
        "p90": ranked[math.ceil(0.9 * len(ranked)) - 1],
        "most": ranked[-1],
        "least": ranked[0],
    }


def _percentiles(values: list) -> dict | None:
    """10th, 50th and 90th percentiles (linear), for the effects."""
    if not values:
        return None
    ranked = sorted(values)

    def at(p: float) -> float:
        k = (len(ranked) - 1) * p
        lo, hi = math.floor(k), math.ceil(k)
        return round(ranked[lo] + (ranked[hi] - ranked[lo]) * (k - lo), 2)

    return {"p10": at(0.1), "median": at(0.5), "p90": at(0.9)}


def _readers_plans(answered: list[dict], mode: str, subject: str) -> dict:
    """The plans on whose ``subject`` side each reader gets the rate, and all of them.
    The design measured the base plan's side only."""
    by: dict[str, set] = {name: set() for name in READERS}
    for r in answered:
        result = r["readers"].get(subject)
        if result is None:
            continue
        for name in READERS:
            if result[mode][name]:
                by[name].add(r["record_id"])
    union = set().union(*by.values())
    return {**{name: len(v) for name, v in by.items()}, "plans": len(union)} | (
        {"records": sorted(union)} if subject == "optimized" else {}
    )


def totals(rows: list[dict]) -> dict:
    answered = [r for r in rows if r["status"] == "answered"]
    phases = [(r, p) for r in answered for p in r["labels"]]
    kinds = Counter(p["kind"] for _, p in phases)
    labelled = [(r, p) for r, p in phases if p["kind"] in ("label", "tie")]
    by_phase = Counter(p["phase"] for _, p in labelled)
    none_by_goal = Counter(r["goal"] for r, p in phases if p["kind"] == "none")
    wd = [(r, p) for r, p in phases if "withdrawals" in p["tested"]]
    nothing_out = [(r, p) for r, p in wd if p["nothing_out"]]
    phrases = [p["phrase"] for _, p in labelled if "phrase" in p]
    hsa = [p["hsa_drawn"] for _, p in wd]
    wd_labels = [p for _, p in labelled if p["top"] == "withdrawals"]
    effects_by_goal = {
        goal: [p["effects"][p["top"]] for r, p in labelled if r["goal"] == goal]
        for goal in ("estate", "spending")
    }
    held = Counter(p["held"] for _, p in phases if "held" in p)
    ratios = [p["held_ratio"] for _, p in labelled if "held_ratio" in p]
    all_paths = [p["all_paths"] for _, p in phases if "all_paths" in p]
    all_paths_by_phase = {
        k: Counter(p["all_paths"] for _, p in phases if "all_paths" in p and p["phase"] == k)
        for k in KINDS
    }
    conversion_labels = [
        p for _, p in labelled if "later_conversions_removed" in p and p["top"] == "conversions"
    ]
    removed = [p["later_conversions_removed"] for p in conversion_labels]
    moved = [
        p["later_withdrawals_moved"]
        for _, p in labelled
        if "later_withdrawals_moved" in p and p["top"] == "withdrawals"
    ]
    reasons = Counter(r["undo_reason"] for r in answered)
    plans_labelled = [
        r for r in answered if any(p["kind"] in ("label", "tie") for p in r["labels"])
    ]
    accounts = [r["accounts"] for r in answered]
    printed, moved_lines, ends, largest = Counter(), Counter(), Counter(), Counter()
    for acc in accounts:
        for end in acc["ends"]:
            ends[end["phase"]] += 1
            printed.update(f"{end['phase']}:{a}" for a in end["printed"])
            moved_lines.update(f"{end['phase']}:{a}" for a in end["moved"])
            largest[f"{end['phase']}:{end['largest']}"] += 1
    small = Counter()
    for acc in accounts:
        small.update(acc["small"])
    seconds = {
        goal: _spread([r["seconds"] for r in answered if r["goal"] == goal])
        for goal in ("estate", "spending")
    }
    return {
        "records": len(rows),
        "answered": len(answered),
        "undo": dict(Counter(str(r["undo"]) for r in answered)),
        "undo_reasons": dict(sorted(reasons.items())),
        "seconds": seconds,
        "label": {
            "tested": len(phases),
            "kinds": dict(sorted(kinds.items())),
            "labelled": dict(Counter(p["top"] for _, p in labelled)),
            "labelled_by_phase": {k: by_phase.get(k, 0) for k in KINDS},
            "same_as_lead": sum(p["same_as_lead"] is True for _, p in labelled),
            "differs": sum(p["same_as_lead"] is False for _, p in labelled),
            "differs_conversions": sum(
                p["same_as_lead"] is False and p["top"] == "conversions" for _, p in labelled
            ),
            "none_by_goal": {g: none_by_goal.get(g, 0) for g in ("estate", "spending")},
            "ties": [f"{r['record_id']}:{p['phase']}" for r, p in phases if p["kind"] == "tie"],
            "negative": Counter(c for _, p in phases for c in p["negative"]),
            "self_check_failed": reasons.get("self_check", 0),
            "effects": {g: _percentiles(v) for g, v in effects_by_goal.items()},
            "spending_at_most": {
                str(cap): sum(v <= cap for v in effects_by_goal["spending"]) for cap in (600, 1000)
            },
            "need_at_most": {
                str(cap): sum(v <= cap for v in effects_by_goal["estate"]) for cap in (600, 1000)
            },
            "withdrawals_tested": len(wd),
            "nothing_out": len(nothing_out),
            "nothing_out_only_test": sum(
                p["tested"] == ["withdrawals"] and p["kind"] == "none" for _, p in nothing_out
            ),
            "nothing_out_conversions_label": sum(
                p["label"] == ["conversions"] and p["lead"] == "withdrawals" for _, p in nothing_out
            ),
            "phrase": {
                "labels": len(phrases),
                "agrees": sum(x["agrees"] for x in phrases),
                "opposite": sum(x["opposite"] for x in phrases),
            },
            "hsa_moved": {
                "any": sum(abs(x) > 1.0 for x in hsa),
                "over_floor": sum(abs(x) > 500.0 for x in hsa),
                "labels_over_floor_a_year": sum(
                    abs(p["hsa_drawn"]) > 500.0 * p["years"] for p in wd_labels
                ),
            },
            "later": {
                "conversions_removed": _percentiles(removed),
                "conversions_all_removed": sum(
                    p["later_conversions_all_removed"] for p in conversion_labels
                ),
                "conversions_over_999": sum(
                    p["later_conversions_over_999"] for p in conversion_labels
                ),
                "conversions_labels": len(removed),
                "withdrawals_moved": _percentiles(moved),
                "cut_by": dict(
                    Counter(p["later_cut_by"] for _, p in labelled if "later_cut_by" in p)
                ),
            },
            "held": dict(sorted(held.items())),
            "held_ratio": _percentiles(ratios),
            "held_within_10pct": sum(abs(x - 1) <= 0.1 for x in ratios),
            "all_paths": dict(Counter(all_paths)),
            "all_paths_by_phase": {k: dict(v) for k, v in all_paths_by_phase.items()},
            "plans_labelled": len(plans_labelled),
            "spending_plans": sum(r["goal"] == "spending" for r in answered),
            "spending_plans_labelled": sum(r["goal"] == "spending" for r in plans_labelled),
            "disclosure": sum(r["disclosure"] for r in answered),
        },
        "load": {
            when: {
                key: _spread([r["load"][when][key] for r in answered])
                for key in ("numbers", "requires")
            }
            for when in ("before", "after")
        },
        "payload": {
            when: _spread([r["payload"][when] for r in answered]) for when in ("before", "after")
        },
        "guard": {
            text: {
                "strict": sum(r["guard"][text]["strict"] for r in answered),
                "lenient": sum(r["guard"][text]["lenient"] for r in answered),
                "failed": dict(
                    sorted(Counter(c for r in answered for c in r["guard"][text]["failed"]).items())
                ),
                "records": [r["record_id"] for r in answered if not r["guard"][text]["strict"]],
            }
            for text in TEXTS
        },
        "leaks": {name: sum(r["leaks"][name] for r in answered) for name in LEAKS},
        "accounts": {
            "ends": {k: ends.get(k, 0) for k in KINDS},
            "printed": dict(sorted(printed.items())),
            "moved": dict(sorted(moved_lines.items())),
            "largest": dict(sorted(largest.items())),
            "rows_per_plan": _spread([a["rows"] for a in accounts]),
            "small": {a: small.get(a, 0) for a in ACCOUNTS},
            "sides": sum(a["sides"] for a in accounts),
            "sides_off": sum(a["sides_off"] for a in accounts),
            "misses": sum(a["misses"] for a in accounts),
        },
        "readers": {
            mode: {s: _readers_plans(answered, mode, s) for s in ("base", "optimized")}
            for mode in ("off", "on")
        },
    }


def problems(rows: list[dict]) -> list[str]:
    """What fails the run: a leak, a phase end whose account lines miss Savings held by
    more than a cent, a plan without its labels (its self-check failed, or another
    reason), or more plans open to a reader of the heirs' tax rate without the account
    split than the design found."""
    out = []
    for r in rows:
        if r["status"] != "answered":
            continue
        for name in LEAKS:
            if r["leaks"][name]:
                out.append(f"{r['record_id']}: {r['leaks'][name]} {name} leak(s)")
        if r["accounts"]["misses"]:
            out.append(f"{r['record_id']}: account lines miss Savings held")
        if r["undo_reason"] != "ok":
            out.append(f"{r['record_id']}: no labels ({r['undo_reason']})")
    t = totals(rows)
    if t["readers"]["off"]["base"]["plans"] > DESIGN["readers_split_off"]:
        out.append(
            "readers of the heirs' tax rate without the split, on the base plan: "
            f"{t['readers']['off']['base']['plans']} plans, more than the design's "
            f"{DESIGN['readers_split_off']}"
        )
    return out


# The markdown -------------------------------------------------------------------------

PHASE_NAMES = {
    "pre_ss": "Pre-Social Security",
    "partial_benefit": "Partial benefit",
    "full_benefit": "Full benefit",
    "early_rmd": "Early RMD",
    "last_ten": "Last ten",
}
ACCOUNT_NAMES = {"taxable": "Taxable", "pretax": "Pre-tax", "roth": "Roth", "hsa": "HSA"}


def _cell(s: dict | None, money: bool = False) -> str:
    if not s:
        return "n/a"
    f = (lambda x: f"${x:,.0f}") if money else (lambda x: f"{x:g}")
    return " / ".join(f(s[k]) for k in ("p10", "median", "p90"))


def _spread_cell(s: dict | None, least: bool = False) -> str:
    if not s:
        return "n/a"
    out = f"{s['median']:,g} / {s['p90']:,} / {s['most']:,}"
    return out + (f"; least {s['least']:,}" if least else "")


def _counts(d: dict) -> str:
    return ", ".join(f"{k} {v:,}" for k, v in d.items()) or "none"


def _legend() -> list[str]:
    return [
        "How to read it:",
        "",
        "- **Tested**: a changed phase whose conversions or withdrawal mix moved; each "
        "moved change is taken out of the phase's years and the optimized plan replayed on "
        "the average-return path with every other year left to its rules. **Label**: the "
        "change with the largest effect above $500 (a year, on a spending plan); **tie**: "
        "two above it within $500 of each other; **none**: no change above it; **short**: "
        "taking a change out leaves the path short of the need, so nothing is said.",
        "- **The same as the lead**: the label is the change of the phase's lead line.",
        "- **Nothing out**: a withdrawal mix whose replay draws the same as the plan; it is "
        "never an effect.",
        "- **The withdrawal phrase**: what taking the mix out removes, account by account, "
        "against how the lines moved against the base plan; it agrees where every moved "
        "line moves the phrase's way, and is opposite where one moves the other way.",
        "- **Later years held**: each tested change's effect again, with every later "
        "year's conversions and withdrawals (the HSA's included) held at the optimized "
        "plan's own dollars and the income cap lifted there. Never said.",
        "- **All paths**: on plans judged at their need, the labelled change's effect on "
        "heirs over the 1,000 paths, as the median path by path on the paths both versions "
        "fund. Never said.",
        "- **Prose load**: the numbers the must-say claims make the prose hold, and the "
        "phrases they require, without the labels (before) and with them (after). Median "
        "/ 90th percentile (nearest rank) / most, per plan.",
        "- **Account lines**: each phase end's four lines under Savings held. A row prints "
        "unless both plans round to $0; it moved when the plans differ by more than $500.",
        "- **The heirs' tax rate's readers**: plans on which a reader working from printed "
        "figures only gets the rate within 0.5%, never computing it here.",
    ]


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    t = totals(rows)
    lines = [
        "# The most impactful label and savings by account on each MVP1 record",
        "",
        f"Owl plans pinned to {planning_date}; market set `{MARKET_SET}`; the interim weakness "
        "library; the scripted policy, so no model was called; packet 2 built with the Owl "
        "replay's rule words, as the harness serves it since build step 6; written by "
        "`benchmark/mvp1/label_table.py`."
        + _versions_line(versions)
        + (f" Undo replays `{versions['undo']}`." if versions else ""),
        "",
        *_legend(),
        "",
    ]
    if not t["answered"]:
        return "\n".join(lines + ["No record was answered."]) + "\n"
    lb, d = t["label"], DESIGN
    kinds = lb["kinds"]
    labelled = lb["labelled"]
    held = lb["held"]
    lines += [
        "## The label",
        "",
        "| What | Count | Design |",
        "| --- | --- | --- |",
        f"| Records | {t['records']}: {t['answered']} answered; undo {_counts(t['undo'])} | |",
        f"| Changed phases tested | {lb['tested']:,} | {d['tested']:,} |",
        f"| Labelled (conversions / withdrawal mix), a near tie under its larger effect | "
        f"{kinds.get('label', 0) + kinds.get('tie', 0)} "
        f"({labelled.get('conversions', 0)} / {labelled.get('withdrawals', 0)}) | "
        f"{sum(d['labelled'].values())} ({d['labelled']['conversions']} / "
        f"{d['labelled']['withdrawals']}) |",
        "| Labelled, by phase ("
        + ", ".join(PHASE_NAMES[k] for k in KINDS)
        + f") | {', '.join(str(lb['labelled_by_phase'][k]) for k in KINDS)} | "
        f"{', '.join(str(d['labelled_by_phase'][k]) for k in KINDS)} |",
        f"| The same as the lead / differs (of which conversions) | {lb['same_as_lead']} / "
        f"{lb['differs']} ({lb['differs_conversions']}) | {d['same_as_lead']} / {d['differs']} "
        f"({d['differs']}) |",
        f"| None (need plans / spending plans) | {kinds.get('none', 0)} "
        f"({lb['none_by_goal']['estate']} / {lb['none_by_goal']['spending']}) | "
        f"{sum(d['none'].values())} ({d['none']['need']} / {d['none']['spending']}) |",
        f"| Near ties | {len(lb['ties'])}: {', '.join(lb['ties']) or 'none'} | {d['ties']} |",
        f"| Short (taking a change out leaves the path short) | {kinds.get('short', 0)} | |",
        f"| Negative effects beyond -$500, logged | {_counts(lb['negative'])} | "
        f"{d['negative']}, all withdrawal mixes |",
        f"| Self-check failures | {lb['self_check_failed']} | 0 |",
        f"| Plans without labels, by reason | "
        f"{_counts({k: v for k, v in t['undo_reasons'].items() if k != 'ok'})} | |",
        f"| Withdrawal mixes that take nothing out | {lb['nothing_out']} of "
        f"{lb['withdrawals_tested']} tested; the only test of {lb['nothing_out_only_test']} "
        f"phases with no label; the lead's own change in "
        f"{lb['nothing_out_conversions_label']} phases the conversions label | "
        f"{d['nothing_out']} of {d['withdrawals_tested']}; {d['nothing_out_only_test']}; "
        f"{d['nothing_out_conversions_label']} |",
        f"| The withdrawal phrase against the lines against the base plan | agrees on "
        f"{lb['phrase']['agrees']} of {lb['phrase']['labels']}; opposite on an account on "
        f"{lb['phrase']['opposite']} | {d['phrase']['agrees']} of "
        f"{d['labelled']['withdrawals']}; {d['phrase']['opposite']} |",
        f"| Withdrawal mixes that move the span's HSA draws, net over its years | "
        f"{lb['hsa_moved']['any']} ({lb['hsa_moved']['over_floor']} by more than $500); "
        f"{lb['hsa_moved']['labels_over_floor_a_year']} labels by more than $500 a year | "
        f"{d['hsa_moved']['any']} ({d['hsa_moved']['over_floor']}), each year's change "
        f"summed unsigned; {d['hsa_moved']['labels_over_floor_a_year']} |",
        f"| Plans with the disclosure | {lb['disclosure']} | {d['disclosure']} |",
        f"| Plans with a label | {lb['plans_labelled']} ({lb['spending_plans_labelled']} of "
        f"the {lb['spending_plans']} spending plans) | {d['plans_labelled']} "
        f"({d['spending_plans_labelled']}) |",
        "",
        "## Sizes and robustness",
        "",
        "| What | Count | Design |",
        "| --- | --- | --- |",
        f"| The label's effect on need plans, 10th / 50th / 90th percentile | "
        f"{_cell(lb['effects']['estate'], money=True)} | |",
        f"| The label's effect on spending plans, a year | "
        f"{_cell(lb['effects']['spending'], money=True)}; at $600 or less "
        f"{lb['spending_at_most']['600']}, at $1,000 or less {lb['spending_at_most']['1000']} "
        "| |",
        f"| Need-plan labels at $600 or less, at $1,000 or less | "
        f"{lb['need_at_most']['600']}, {lb['need_at_most']['1000']} | |",
        f"| The outcome with later years held at the optimized plan's dollars | the same in "
        f"{held.get('same', 0) + held.get('none', 0)} ({held.get('same', 0)} labels, "
        f"{held.get('none', 0)} with none in both); moved to the other change "
        f"{held.get('moved', 0)}, lost {held.get('lost', 0)}, gained {held.get('gained', 0)} "
        f"| {d['held_same']} |",
        f"| The label's figure held over as built, 10th / 50th / 90th percentile | "
        f"{_cell(lb['held_ratio'])}; within 10% on {lb['held_within_10pct']} | |",
        f"| Need-plan labels whose all-path effect is above $500 / below -$500 / within | "
        f"{lb['all_paths'].get('higher', 0)} / {lb['all_paths'].get('lower', 0)} / "
        f"{lb['all_paths'].get('same', 0)} | {d['all_path']['above']} / "
        f"{d['all_path']['below']} of {d['all_path']['labels']} |",
        "| All-path above $500, by phase | "
        + ", ".join(
            f"{PHASE_NAMES[k]} {lb['all_paths_by_phase'][k].get('higher', 0)} of "
            f"{sum(lb['all_paths_by_phase'][k].values())}"
            for k in KINDS
        )
        + " | |",
        f"| Later conversions a conversions label's change removes, 10th / 50th / 90th "
        f"percentile | {_cell(lb['later']['conversions_removed'])}; all on "
        f"{lb['later']['conversions_all_removed']} of {lb['later']['conversions_labels']} "
        f"(over 99.9% on {lb['later']['conversions_over_999']}) | |",
        f"| Later withdrawals a withdrawal-mix label's change moves, by account totals | "
        f"{_cell(lb['later']['withdrawals_moved'])} | |",
        f"| Conversion labels whose later conversions fall by more than $500: cut by the "
        f"income cap / by the smaller share | {lb['later']['cut_by'].get('cap', 0)} / "
        f"{lb['later']['cut_by'].get('balance', 0)} | |",
        "| The replay's seconds per plan, need plans (median / 90th / most) | "
        f"{_seconds(t['seconds']['estate'])} | |",
        "| The replay's seconds per plan, spending plans | "
        f"{_seconds(t['seconds']['spending'])} | |",
        "",
        "## The packet",
        "",
        "| What | Before the labels | With them | Design |",
        "| --- | --- | --- | --- |",
        f"| Numbers the prose must hold | {_spread_cell(t['load']['before']['numbers'])} | "
        f"{_spread_cell(t['load']['after']['numbers'])} | "
        f"{' / '.join(map(str, d['load']['before']))} to "
        f"{' / '.join(map(str, d['load']['after']))} |",
        f"| Required phrases | {_spread_cell(t['load']['before']['requires'])} | "
        f"{_spread_cell(t['load']['after']['requires'])} | "
        f"{' / '.join(map(str, d['requires']['before']))} to "
        f"{' / '.join(map(str, d['requires']['after']))} |",
        f"| Payload characters | {_spread_cell(t['payload']['before'])} | "
        f"{_spread_cell(t['payload']['after'])} | |",
    ]
    for text, name, design in (
        ("prose", "code-written prose", f"at least {d['guard']}"),
        ("plain", "plain prose", f"at least {d['guard']}"),
        (
            "reply",
            "code-written reply, with the table (since step 6 the harness guards the prose "
            "and appends the table)",
            f"measured, not gated: {d['guard_reply_before']} of 252 at step 5's commit",
        ),
    ):
        g = t["guard"][text]
        records = "all" if len(g["records"]) == t["answered"] else ", ".join(g["records"])
        lines.append(
            f"| Guard on the {name} | | strict {g['strict']} of "
            f"{t['answered']}, lenient {g['lenient']}; failed: {_counts(g['failed'])}; "
            f"records: {records or 'none'} | {design} |"
        )
    leaks = t["leaks"]
    lines += [
        f"| Leak scan | | protected terms {leaks['protected']}, a rule's line stated "
        f"{leaks['rule_line']}, single-year figures in a tagged phase {leaks['single_year']} "
        "| 0 |",
        "",
        "## Savings by account",
        "",
        "| Phase end | Ends | Taxable prints / moved | Pre-tax prints / moved | Roth prints / "
        "moved | HSA prints / moved | Largest difference |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    acc = t["accounts"]
    for k in KINDS:
        cells = [
            f"{acc['printed'].get(f'{k}:{a}', 0)} / {acc['moved'].get(f'{k}:{a}', 0)}"
            for a in ACCOUNTS
        ]
        most = {a: acc["largest"].get(f"{k}:{a}", 0) for a in ACCOUNTS}
        lines.append(
            f"| {PHASE_NAMES[k]} | {acc['ends'][k]} | {' | '.join(cells)} | "
            + ", ".join(f"{ACCOUNT_NAMES[a]} {n}" for a, n in most.items() if n)
            + " |"
        )
    lines += [
        "",
        "| What | Count | Design |",
        "| --- | --- | --- |",
        f"| Account rows per plan (median / 90th / most; least) | "
        f"{_spread_cell(acc['rows_per_plan'], least=True)} | "
        f"{' / '.join(map(str, d['rows_per_plan'][:3]))}; least {d['rows_per_plan'][3]} |",
        "| Plan sides whose rounded parts add to Savings held only within $1 or $2, halves "
        f"rounded up as printed | {acc['sides_off']:,} of {acc['sides']:,} | "
        f"{d['sides_off']} of {d['sides']:,}, halves rounded to even |",
        "| Small rows (under $1,000) | "
        + ", ".join(f"{ACCOUNT_NAMES[a]} {acc['small'][a]}" for a in ACCOUNTS)
        + f" | Taxable {d['small_rows']['taxable']}, Pre-tax {d['small_rows']['pretax']}, "
        f"HSA {d['small_rows']['hsa']} |",
        f"| Phase ends whose parts miss Savings held by more than a cent | {acc['misses']} | 0 |",
        "",
        "## The heirs' tax rate's readers",
        "",
        "| Readers | Plan side | By the HSA | By the pre-tax account | "
        "From the end's Savings held | Plans | Design |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for mode, name, design in (
        ("off", "Without the account split", f"at most {d['readers_split_off']} (21 / 17 / 0)"),
        ("on", "With it", f"about {d['readers_split_on']}"),
    ):
        for subject, side in (("base", "Base plan"), ("optimized", "Optimized plan")):
            r = t["readers"][mode][subject]
            plans = f"{r['plans']}" + (f": {', '.join(r['records'])}" if r.get("records") else "")
            lines.append(
                f"| {name} | {side} | {r['hsa']} | {r['pretax']} | {r['end']} | {plans} | "
                f"{design if subject == 'base' else 'not measured'} |"
            )
    lines += [
        "",
        "## Records",
        "",
        "| Record | Goal | Labels (none, tie, short) | Seconds | Numbers before, after | "
        "Guard: prose, plain, reply | Account rows |",
        "| --- | --- | --- | ---: | --- | --- | ---: |",
    ]
    for r in rows:
        if r["status"] != "answered":
            lines.append(f"| {r['record_id']} | handed off: {r['status']} | | | | | |")
            continue
        k = Counter(p["kind"] for p in r["labels"])
        labels = ", ".join(
            f"{p['phase']} {'+'.join(p['label']) if p['label'] else p['kind']}" for p in r["labels"]
        )
        guard = ", ".join("pass" if r["guard"][x]["strict"] else "BLOCK" for x in TEXTS)
        lines.append(
            f"| {r['record_id']} | {r['goal']} | {labels or 'none tested'} "
            f"({k.get('none', 0)}, {k.get('tie', 0)}, {k.get('short', 0)}) | "
            f"{r['seconds']:.1f} | {r['load']['before']['numbers']}, "
            f"{r['load']['after']['numbers']} | {guard} | {r['accounts']['rows']} |"
        )
    return "\n".join(lines) + "\n"


def _seconds(s: dict | None) -> str:
    if not s:
        return "n/a"
    return f"{s['median']:.1f} / {s['p90']:.1f} / {s['most']:.1f}"


def table_versions() -> dict:
    """What `packet2_table` records, the undo replays' version among them."""
    from .packet2_table import table_versions as packet2_versions

    return packet2_versions()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draws", type=int, default=14)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="rewrite label_table.md from label_table.json without running",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "label_table.json").read_text())
        (HERE / "label_table.md").write_text(
            _markdown(saved["rows"], saved["planning_date"], saved.get("versions"))
        )
        return 0
    from analyst_agent.config import Settings

    ids = records.record_ids(args.draws)
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(_one, ids))
    planning_date = Settings().planning_date
    versions = table_versions()
    (HERE / "label_table.json").write_text(
        json.dumps(
            {
                "planning_date": planning_date,
                "versions": versions,
                "market_set": MARKET_SET,
                "draws": args.draws,
                "workers": args.workers,
                "path_tax_detail": _engines().simulator.path_tax_detail,
                "total_s": round(time.monotonic() - started, 1),
                "totals": totals(rows),
                "rows": rows,
            },
            indent=1,
        )
        + "\n"
    )
    text = _markdown(rows, planning_date, versions)
    (HERE / "label_table.md").write_text(text)
    print(text.split("\n## Records")[0])
    found = problems(rows)
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
