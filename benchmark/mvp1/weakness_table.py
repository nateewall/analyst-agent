"""The interim weakness rules on both plans of every MVP1 record, scored against the
labels and the light checker.

For each record, through the real engines (`owl_engines`, market set ``loop-v0``) and in
the run's order: the base plan as it stands is simulated (B0h), Owl optimizes it, and
the optimized plan is simulated (V0h). Each simulation goes to the interim library
(`analyst_agent.weaknesses.interim`) as the harness hands it over, a `PlanSubject` of the
plan, the strategy and the simulation. The library reads each plan's years on its mean
path, its metrics and, for ``ss_bridge``, the plan document.

Each rule's verdict on the base plan, all but the bridge to Social Security's (below), is
scored two ways:

- against the spec's label (``benchmark/ranges/specs/<spec>_label.yaml``): a weakness
  the label lists as present is expected present; one it lists as absent, or does not
  list, is expected absent. None counts as absent. The labels' other scenarios (such as
  ``tax_torpedo``) are not scored;
- against the light checker (`benchmark.mccheck_lite.signatures`), run on the record as
  the sampler drew it: its own projection of the record on one median-return path, at the
  stated need. A test that needs data the record lacks counts as not fired.

The bridge to Social Security (``ss_bridge``) is not scored (`UNSCORED`): the benchmark's
BR label and the checker's ``ss_bridge`` test state another weakness, a claim made early
although a later claim would pay, while the rule measures the savings drawn before Social
Security is paid in full. The earlier interim rule (interim-0.1), which tested that claim,
is kept here as a diagnostic of the BR label (`claim_timing`, `br_diagnostic`).

The optimized plan's status against the base plan (resolved, remaining, new, absent) is
counted as `weaknesses.compare` sets it. Writes ``weakness_table.json`` and
``weakness_table.md`` next to this file.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.weakness_table [--workers 3]
    uv run python -m benchmark.mvp1.weakness_table --markdown-only   # rewrite the .md only

No model tokens; about seven minutes on three workers.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

import yaml

from . import records
from .convert import ConvertRefused, record_to_plan
from .replay_table import MARKET_SET, _versions_line, engine_versions

HERE = Path(__file__).resolve().parent
RULE_IDS = (
    "income_valley",
    "bracket_usage",
    "shortfall_risk",
    "rmd_pressure",
    "early_access",
    "ss_bridge",
)
SHORT = {
    "income_valley": "IV",
    "bracket_usage": "BU",
    "shortfall_risk": "SR",
    "rmd_pressure": "RM",
    "early_access": "EA",
    "ss_bridge": "BR",
}
# Rules not scored against the label and the checker: the benchmark's BR label and the
# checker's ss_bridge test state a different weakness from the interim rule of that name
# (a claim made early although a later claim would pay). Any scoring that joins the
# interim measures to the labels by weakness_id must skip these. See `br_diagnostic`.
UNSCORED = ("ss_bridge",)
# The benchmark's BR claim (claims.md, "BR ss_bridge": a claim made early although
# delaying to 70 would pay), as the earlier interim rule (interim-0.1) tested it: a claim
# at BR_CLAIM_AGE or earlier, still to come, by a claimant who lives in the plan to
# BR_HORIZON_AGE or later.
BR_CLAIM_AGE = 65.0
BR_HORIZON_AGE = 85
PLANS = ("base", "optimized")
STATUSES = ("resolved", "remaining", "new", "absent")
LABEL_CLASSES = (
    "present (primary)",
    "present (secondary)",
    "absent (primary)",
    "absent (secondary)",
    "not listed",
)
# Each rule's diagnostics kept in the JSON (the rule's ``detail``), the RMD rule's two
# other benchmark triggers among them.
DIAGNOSTICS = {
    "income_valley": ("window", "low_years", "rmd_rate"),
    "bracket_usage": ("crossing_checks",),
    "shortfall_risk": ("success",),
    "rmd_pressure": ("today", "jump", "in_24", "irmaa"),
    "early_access": ("gap_years",),
    "ss_bridge": ("years", "first", "end", "drawn", "savings", "success"),
}


@cache
def _label(spec: str) -> dict:
    return yaml.safe_load((records.SPECS_DIR / f"{spec}_label.yaml").read_text())


def label_of(spec: str, weakness_id: str) -> dict:
    """How the spec's label lists a weakness: its class ("present (primary)", ...,
    "not listed") and whether its note asks to confirm it with the checker."""
    listed = {s["id"]: s for s in _label(spec).get("scenarios", [])}
    s = listed.get(weakness_id)
    if s is None:
        return {"class": "not listed", "confirm": False}
    note = s.get("note") or ""
    return {"class": f"{s['expected']} ({s['role']})", "confirm": "confirm with checker" in note}


def light_checker(rid: str) -> dict:
    """The light checker's verdict and detail on the six weaknesses, at the stated need."""
    from ..mccheck_lite.signatures import Ctx, run_all

    values, hidden = records.checker_inputs(rid)
    out = run_all(Ctx(values, hidden))
    return {
        wid: {"fired": out[wid][0] if out[wid][0] == "needs_data" else bool(out[wid][0]),
              "detail": out[wid][1]}
        for wid in RULE_IDS
    }  # fmt: skip


def _get(row, name: str):
    return row[name] if isinstance(row, dict) else getattr(row, name)


def claim_timing(rows, facts) -> dict | None:
    """The benchmark's BR test, as the earlier interim rule (interim-0.1) made it, on a
    plan's rows and its facts (`interim.plan_facts`): the earliest Social Security claim
    still to come (a person with a benefit whose claim falls in the plan's first year or
    later; the earliest by age, a tie going to the first person), present when it is at
    `BR_CLAIM_AGE` or earlier and the claimant lives in the plan to `BR_HORIZON_AGE` or
    later. Claim ages are plan facts, so it is the same on both plans.

    None: no rows, no plan facts, or no claim still to come."""
    from analyst_agent.weaknesses import interim

    if not rows or facts is None:
        return None
    rows = interim.check_rows(rows)
    if len(facts.claim_ages) != len(_get(rows[0], "ages")):
        raise interim.RowsError("the plan facts and the rows name different numbers of people")
    first = int(_get(rows[0], "year"))
    pending = [
        (age, p)
        for p, (age, pia, born) in enumerate(
            zip(facts.claim_ages, facts.pia_monthly, facts.birth_years, strict=True)
        )
        if pia > 0 and born + age >= first - interim.EPS
    ]
    if not pending:
        return None
    age, p = min(pending)
    alive = [_get(r, "ages")[p] for r in rows if _get(r, "ages")[p] is not None]
    horizon = alive[-1] if alive else 0
    early = age <= BR_CLAIM_AGE + interim.EPS
    present = early and horizon >= BR_HORIZON_AGE - interim.EPS
    return {"present": present, "claim_age": _plain(float(age)), "horizon_age": horizon}


def status(base: dict | None, optimized: dict | None) -> str:
    """The comparison's status (`weaknesses.compare`) from the two measures."""
    was = base is not None and base["present"]
    now = optimized is not None and optimized["present"]
    if was and now:
        return "remaining"
    if was:
        return "resolved"
    return "new" if now else "absent"


def _plain(value):
    if isinstance(value, float):
        return round(value, 6)
    return value


def _one(rid: str) -> dict:
    from analyst_agent.config import Settings
    from analyst_agent.engines import CannotRepresent
    from analyst_agent.engines.owl import owl_engines
    from analyst_agent.placeholders import MARKET_SETS
    from analyst_agent.weaknesses import PlanSubject, interim, interim_weaknesses

    engines = owl_engines(Settings())
    library = interim_weaknesses()
    market_set = MARKET_SETS[MARKET_SET]
    spec, _ = records.split_id(rid)
    rec = records.record(rid)
    row: dict = {"record_id": rid, "spec": spec, "filing_status": rec["filing_status"]}
    try:
        plan = record_to_plan(rec, rid, spec=spec).plan
    except ConvertRefused as error:
        return row | {"status": "convert_refused", "note": str(error)}
    simulator = engines.simulator
    # The run's order: the base plan first, so a refusal comes before any solve.
    try:
        base = simulator.simulate(plan, None, market_set)
        solution = engines.optimizer.optimize(plan, "s1")
        optimized = simulator.simulate(plan, solution, market_set)
    except CannotRepresent as error:
        return row | {"status": error.reason_code, "note": str(error)}
    subjects = {
        "base": PlanSubject(subject="base", plan=plan, solution=None, simulation=base),
        "optimized": PlanSubject(
            subject="optimized", plan=plan, solution=solution, simulation=optimized
        ),
    }
    measures: dict = {}
    diagnostics: dict = {}
    dropped: dict = {}
    for name, subject in subjects.items():
        # The measure without its words: the rules return values and verdicts only.
        evaluated = library.evaluate(subject)
        found = {m.weakness_id: m.model_dump(exclude={"text"}) for m in evaluated}
        if name == "optimized":
            # The options the explanation leaves out for the bridge, and why.
            dropped = {
                o.option_id: o.reason
                for m in evaluated
                if m.weakness_id == "ss_bridge" and m.text is not None
                for o in m.text.dropped_options
            }
        measures[name] = {
            wid: None
            if wid not in found
            else {"present": found[wid]["present"], "value": found[wid]["value"]}
            for wid in RULE_IDS
        }
        # The same rules called directly for their diagnostics: they must give the
        # library's measures.
        rows, metrics, facts = interim.inputs(subject)
        diagnostics[name] = {}
        for wid in RULE_IDS:
            detail: dict = {}
            again = interim.RULES[wid](rows, metrics, facts, interim.T, detail)
            if again != found.get(wid):
                raise AssertionError(f"{rid} {name} {wid}: the rule and the library differ")
            diagnostics[name][wid] = {k: _plain(detail.get(k)) for k in DIAGNOSTICS[wid]}
    # The benchmark's BR test on the base plan: a plan fact, the same on both plans.
    base_rows, _, base_facts = interim.inputs(subjects["base"])
    timing = claim_timing(base_rows, base_facts)
    checker = light_checker(rid)
    need = solution.need
    return row | {
        "status": "answered",
        "objective": solution.objective,
        "need": "short" if need is not None and need.short else "funded",
        "success": {
            "base": base.metrics["probability_of_success"],
            "optimized": optimized.metrics["probability_of_success"],
        },
        "years": len(base.yearly),
        "rules": {
            wid: {
                "label": label_of(spec, wid)["class"],
                "confirm_with_checker": label_of(spec, wid)["confirm"],
                "checker": checker[wid]["fired"],
                "checker_detail": checker[wid]["detail"],
                "base": measures["base"][wid],
                "optimized": measures["optimized"][wid],
                "status": status(measures["base"][wid], measures["optimized"][wid]),
                "base_detail": diagnostics["base"][wid],
                "optimized_detail": diagnostics["optimized"][wid],
            }
            | ({"claim_timing": timing, "dropped_options": dropped} if wid == "ss_bridge" else {})
            for wid in RULE_IDS
        },
    }


# the scores ---------------------------------------------------------------------------


def _verdict(rule: dict) -> bool:
    return rule["base"] is not None and rule["base"]["present"]


def _expected(rule: dict) -> bool:
    return rule["label"].startswith("present")


def _fired(rule: dict) -> bool:
    return rule["checker"] is True


def scores(rows: list[dict], wid: str) -> dict:
    """One rule's scores on the answered records: label and checker agreement (all,
    funded, short), how the label classes fall, the statuses, and the disagreements. On
    the labels whose note asks to confirm the weakness with the checker, how often the
    rule's verdict is what the label expects (agree, disagree), and how often the
    checker's is (checker_agrees).

    A rule in `UNSCORED` keeps its counts, None counts and statuses; its label and
    checker scores are None and its comparisons empty."""
    answered = [r for r in rows if r["status"] == "answered"]
    if wid in UNSCORED:
        out = {
            "records": len(answered),
            "funded": sum(r["need"] == "funded" for r in answered),
            "label": None,
            "label_funded": None,
            "label_short": None,
            "checker": None,
            "checker_funded": None,
            "checker_short": None,
            "none_base": 0,
            "none_one_plan_only": 0,
            "confirm_with_checker": {},
            "by_label_class": {},
            "vs_checker": {},
            "statuses": dict.fromkeys(STATUSES, 0),
            "statuses_funded": dict.fromkeys(STATUSES, 0),
            "disagree_label": [],
            "disagree_checker": [],
        }
        for r in answered:
            rule = r["rules"][wid]
            out["none_base"] += rule["base"] is None
            out["none_one_plan_only"] += (rule["base"] is None) != (rule["optimized"] is None)
            out["statuses"][rule["status"]] += 1
            if r["need"] == "funded":
                out["statuses_funded"][rule["status"]] += 1
        return out
    out: dict = {
        "records": len(answered),
        "funded": sum(r["need"] == "funded" for r in answered),
        "label": 0,
        "label_funded": 0,
        "label_short": 0,
        "checker": 0,
        "checker_funded": 0,
        "checker_short": 0,
        "none_base": 0,
        "none_one_plan_only": 0,
        "confirm_with_checker": {"agree": 0, "disagree": 0, "checker_agrees": 0},
        "by_label_class": {c: {"present": 0, "absent": 0, "none": 0} for c in LABEL_CLASSES},
        "vs_checker": {"both": 0, "rule_only": 0, "checker_only": 0, "neither": 0},
        "statuses": dict.fromkeys(STATUSES, 0),
        "statuses_funded": dict.fromkeys(STATUSES, 0),
        "disagree_label": [],
        "disagree_checker": [],
    }
    for r in answered:
        rule = r["rules"][wid]
        funded = r["need"] == "funded"
        verdict, expected, fired = _verdict(rule), _expected(rule), _fired(rule)
        part = "funded" if funded else "short"
        out["label"] += verdict == expected
        out[f"label_{part}"] += verdict == expected
        out["checker"] += verdict == fired
        out[f"checker_{part}"] += verdict == fired
        out["none_base"] += rule["base"] is None
        out["none_one_plan_only"] += (rule["base"] is None) != (rule["optimized"] is None)
        if rule["confirm_with_checker"]:
            out["confirm_with_checker"]["agree" if verdict == expected else "disagree"] += 1
            out["confirm_with_checker"]["checker_agrees"] += fired == expected
        found = "none" if rule["base"] is None else ("present" if verdict else "absent")
        out["by_label_class"][rule["label"]][found] += 1
        key = {
            (True, True): "both",
            (True, False): "rule_only",
            (False, True): "checker_only",
            (False, False): "neither",
        }[(verdict, fired)]
        out["vs_checker"][key] += 1
        out["statuses"][rule["status"]] += 1
        if funded:
            out["statuses_funded"][rule["status"]] += 1
        entry = {
            "record": r["record_id"],
            "need": r["need"],
            "label": rule["label"],
            "rule": verdict,
            "value": None if rule["base"] is None else rule["base"]["value"],
            "checker": fired,
        }
        if verdict != expected:
            out["disagree_label"].append(entry)
        if verdict != fired:
            out["disagree_checker"].append(entry | {"checker_detail": rule["checker_detail"]})
    return out


def _quantiles(values: list[float]) -> dict:
    if not values:
        return {"measured": 0}
    q = statistics.quantiles(values, n=4, method="inclusive") if len(values) > 1 else values * 3
    return {
        "measured": len(values),
        "zero": sum(v == 0 for v in values),
        "min": min(values),
        "q1": round(q[0], 6),
        "median": round(statistics.median(values), 6),
        "q3": round(q[2], 6),
        "max": max(values),
    }


def distributions(rows: list[dict], wid: str) -> dict:
    """The values each plan gets, over the records where the rule applies, and those of
    the plans it finds the weakness in."""
    answered = [r for r in rows if r["status"] == "answered"]
    out = {}
    for plan in PLANS:
        measured = [r["rules"][wid][plan] for r in answered if r["rules"][wid][plan] is not None]
        out[plan] = _quantiles([m["value"] for m in measured]) | {
            "present": sum(m["present"] for m in measured),
            "present_min": min((m["value"] for m in measured if m["present"]), default=None),
            "absent_max": max((m["value"] for m in measured if not m["present"]), default=None),
        }
    return out


def rmd_triggers(rows: list[dict]) -> dict:
    """The RMD rule's two other benchmark triggers, kept out of the verdict, on the first
    RMD years the rule reads: one whose taxable income is above the top of the
    bracket over the low step top (the 24% bracket or higher under the 2025 law), or an
    IRMAA tier two years after one of them. How many plans each fires on, and on how many
    of those the rule finds no weakness."""
    answered = [r for r in rows if r["status"] == "answered"]
    out = {}
    for plan in PLANS:
        rules = [r["rules"]["rmd_pressure"] for r in answered]
        counts = {}
        for key in ("in_24", "irmaa"):
            fired = [
                r
                for r, rule in zip(answered, rules, strict=True)
                if rule[plan] is not None and rule[f"{plan}_detail"][key]
            ]
            quiet = [r for r in fired if not r["rules"]["rmd_pressure"][plan]["present"]]
            counts[key] = {
                "fired": len(fired),
                "rule_absent": [r["record_id"] for r in quiet],
            }
        out[plan] = counts
    base_flips = sorted(
        set(out["base"]["in_24"]["rule_absent"] + out["base"]["irmaa"]["rule_absent"])
    )
    optimized_flips = sorted(
        set(out["optimized"]["in_24"]["rule_absent"] + out["optimized"]["irmaa"]["rule_absent"])
    )
    out["verdicts_they_would_change"] = {"base": base_flips, "optimized": optimized_flips}
    return out


def br_diagnostic(rows: list[dict]) -> dict:
    """The benchmark's BR label followed with the earlier rule (`claim_timing`) on the
    base plans of the answered records: how often the earlier rule's verdict is what the
    label expects and what the checker finds (all, funded, short), how often it finds
    the claim or is None, how it meets the interim rule ``ss_bridge`` (both, the earlier
    rule only, the interim rule only, neither), and per spec the label's class and the
    plans the checker, the earlier rule and the interim rule each find."""
    answered = [r for r in rows if r["status"] == "answered"]
    out: dict = {
        "records": len(answered),
        "funded": sum(r["need"] == "funded" for r in answered),
        "label": 0,
        "label_funded": 0,
        "label_short": 0,
        "checker": 0,
        "checker_funded": 0,
        "checker_short": 0,
        "present": 0,
        "none": 0,
        "vs_rule": {"both": 0, "earlier_only": 0, "rule_only": 0, "neither": 0},
        "vs_rule_records": {"both": [], "earlier_only": []},
        # Where both find it: why the explanation leaves out the earlier claim, or None.
        "earlier_claim_dropped": {},
        "by_spec": {},
    }
    for r in answered:
        rule = r["rules"]["ss_bridge"]
        timing = rule["claim_timing"]
        earlier = timing is not None and timing["present"]
        now = _verdict(rule)
        part = "funded" if r["need"] == "funded" else "short"
        for key, other in (("label", _expected(rule)), ("checker", _fired(rule))):
            out[key] += earlier == other
            out[f"{key}_{part}"] += earlier == other
        out["present"] += earlier
        out["none"] += timing is None
        key = {
            (True, True): "both",
            (True, False): "earlier_only",
            (False, True): "rule_only",
            (False, False): "neither",
        }[(earlier, now)]
        out["vs_rule"][key] += 1
        if key in out["vs_rule_records"]:
            out["vs_rule_records"][key].append(r["record_id"])
        if key == "both":
            reason = rule.get("dropped_options", {}).get("earlier_claim")
            out["earlier_claim_dropped"][r["record_id"]] = reason
        spec = out["by_spec"].setdefault(
            r["spec"], {"label": rule["label"], "records": 0, "checker": 0, "earlier": 0, "rule": 0}
        )
        spec["records"] += 1
        spec["checker"] += _fired(rule)
        spec["earlier"] += earlier
        spec["rule"] += now
    return out


# the report -------------------------------------------------------------------------


def _where_both(dropped: dict) -> list[str]:
    """Where the earlier rule and the interim rule both find the bridge: the label asks
    for a later claim, and the library's own reason for leaving out the earlier claim."""
    if not dropped:
        return []
    by_reason: dict = {}
    for rid, reason in dropped.items():
        by_reason.setdefault(reason, []).append(rid)
    lines = []
    for reason, rids in by_reason.items():
        said = (
            f"the explanation leaves out the earlier claim there, since {reason}."
            if reason
            else "the explanation keeps the earlier claim there."
        )
        lines.append(
            f"- **Where both find it** ({', '.join(rids)}), the label asks for a later "
            f"claim; {said}"
        )
    return lines


def _count(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _value(wid: str, value: float | None) -> str:
    if value is None:
        return "None"
    if wid in ("shortfall_risk", "ss_bridge"):
        return f"{value * 100:.1f}%"
    if wid == "rmd_pressure":
        return f"{value * 100:.1f}"
    return f"{round(value, 2):g}"  # years: whole years, or a quartile between them


def _measure(wid: str, m: dict | None) -> str:
    if m is None:
        return "None"
    return _value(wid, m["value"]) + ("*" if m["present"] else "")


def _records(entries: list[dict], wid: str) -> str:
    if not entries:
        return "none"
    return ", ".join(
        f"{e['record']} ({_value(wid, e['value'])}{', short' if e['need'] == 'short' else ''})"
        for e in entries
    )


def _legend() -> list[str]:
    return [
        "- **The rules** (all better lower; the lines each is judged against are protected "
        "and live in `Thresholds`):",
        "  - **IV, income valley** (years): the valley years before Social Security and "
        "RMDs. A valley year is lived on taxable or Roth savings, its taxable income is "
        "well under the low step top (the 12% top under the 2025 law), and its tax on one "
        "more dollar is well under the tax on the last dollar of the first RMD years.",
        "  - **BU, tax bracket usage** (years): the years whose pre-tax draw beyond the RMD "
        "pushes taxable income well over a step top (12% or 24%), where that draw is what "
        "crosses it, the year's opening taxable and Roth money could have covered the "
        "excess, and the later years leave room under the same top to take it.",
        "  - **SR, shortfall risk** (percent): one minus the probability of success.",
        "  - **RM, RMD tax pressure** (points): how far the tax on the last dollar of the "
        "first RMD years is above the tax on one more dollar in the plan's first years.",
        "  - **EA, early retirement income gap** (years): the years with an early-withdrawal "
        "penalty, or unfunded while everyone living is 59 or younger. None when nobody is "
        "59 or younger in the first year.",
        "  - **BR, bridge to Social Security** (percent): the spending savings carry "
        "before Social Security is paid in full (the need and the base Medicare premium, "
        "less Social Security and other income), before tax, as a share of the savings at "
        "the start. A year with part of the household's benefit counts by the part still "
        "to come. "
        "Present only when the plan also has shortfall risk. None when Social Security is "
        "paid in full from the first year, or never.",
        "- **Label:** the spec's label. A weakness it lists as present is expected present; "
        "one it lists as absent or does not list is expected absent. None counts as absent. "
        "The label describes the stated need.",
        "- **Checker:** the light checker (`benchmark/mccheck_lite`), on the record as the "
        "sampler drew it, at the stated need. A test that needs data the record lacks "
        "counts as not fired.",
        "- **Labels to confirm with the checker:** the labels whose note asks to confirm "
        "the weakness with the checker. On them the headline counts the base plans on "
        "which the rule's verdict is what the label expects, then those on which the "
        "checker's is, of all such labels.",
        "- **Funded / short:** short records cannot fund their stated need, so both plans "
        "are replayed at the most they can fund (`need_table.md`), while the label and the "
        "checker describe the stated need. They are scored apart.",
        "- **Status:** the optimized plan against the base plan, as the comparison sets it: "
        "resolved (present, then not), remaining (present in both), new (present only in "
        "the optimized plan), absent (in neither, or None).",
    ]


def _paths_and_proxies() -> list[str]:
    return [
        "## What the rules read, and what they stand in for",
        "",
        "- **One path.** The rules read each plan's years on its mean path: the single "
        "path on which every year earns the average returns and inflation the plan was "
        "solved at, replayed by the plan's own rule (`SimulateResult.yearly`). The labels' "
        'claims (`claims.md`) are stated over paths ("in 70% of paths", "the median '
        'path"); the rules read them on this one path. Only shortfall risk reads all 1,000 '
        "paths, through the probability of success.",
        "- **Mean path, not the checker's median path.** The light checker projects the "
        "record itself, not the Owl plan: its own withdrawal order and tax model, on one "
        "path of median returns, at the stated need, with its own 400-path success. The "
        "rules read the engine's plans on the mean path at the level each plan is judged "
        "at. So the two differ where the plans differ from the record's own strategy, "
        "where median and mean returns part, and on short records, where the engine "
        "judges both plans at the most they can fund.",
        "- **The next dollar and the last dollar.** Today's side of IV and RM reads "
        "TaxYear's tax on one more dollar of conversion. The RMD years read the tax on "
        "their last dollar: TaxYear's next-dollar rate, read back to the bracket below "
        "where a year's taxable income sits at a bracket top, as Owl's plans often fill a "
        "bracket exactly. A converted dollar costs the next dollar now and saves the last "
        "dollar later.",
        '- **BU\'s later room** stands in for "the fix gains": the rows cannot rerun the '
        "plan, so a crossing counts only when the later years leave room under the same "
        "top to take that income.",
        "- **BR's shortfall test** stands in for \"the drawdown raises the shortfall "
        'risk": the rows cannot rerun the plan with a shorter bridge, so the bridge is '
        "present only on a plan shortfall risk finds. Its value is a plan fact, the same on "
        "both plans, so its status follows shortfall risk's.",
        "- **SR's line** is fitted to this engine and market set, not taken from "
        "`claims.md`, whose line sits above most of the replay's success rates.",
        "- **RM's other triggers** (taxable income in the 24% bracket or higher in one of "
        "the first RMD years the rule reads, or an IRMAA tier two years after one) are "
        "diagnostics, "
        "not part of the verdict (below).",
        "",
    ]


def _markdown(rows: list[dict], planning_date: str, versions: dict | None = None) -> str:
    answered = [r for r in rows if r["status"] == "answered"]
    refused = [r for r in rows if r["status"] != "answered"]
    weaknesses = (versions or {}).get("weaknesses")
    lines = [
        "# The interim weakness rules on both plans of each MVP1 record",
        "",
        f"Owl plans pinned to {planning_date}; base assumptions, under which the 2025 tax "
        f"law has no end date; market set `{MARKET_SET}` (1,000 paths, seed 1001); written "
        "by `benchmark/mvp1/weakness_table.py`."
        + _versions_line(versions)
        + (f" Weakness library `{weaknesses}`." if weaknesses else ""),
        "",
        "Each plan is simulated by the engine (the base plan as it stands by B0h, the "
        "optimized plan by V0h) and measured by the interim library as the run measures "
        "it. Each rule's verdict on the base plan, all but the bridge to Social Security's, "
        "which no label states, is scored against the label and the light checker; the "
        "optimized plan's status is counted.",
        "",
        *_legend(),
        "",
    ]
    if not answered:
        return "\n".join(lines + ["No record was answered."]) + "\n"
    funded = sum(r["need"] == "funded" for r in answered)
    short = len(answered) - funded
    n = len(answered)
    s = {wid: scores(rows, wid) for wid in RULE_IDS}
    lines += [
        "## Headline",
        "",
        f"Records: {len(rows)}; answered {n} ({funded} funded, {short} short); handed off "
        f"{len(refused)}. Agreement counts the base plans on which the rule's verdict is "
        "what the label (or the checker) expects.",
        "",
        f"| Rule | Label, all /{n} | Funded /{funded} | Short /{short} | Checker, all /{n} "
        f"| Checker, funded /{funded} | None (base) | Labels to confirm with the checker: "
        "rule agrees / checker agrees |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for wid in RULE_IDS:
        a = s[wid]
        if wid in UNSCORED:
            cells = " | ".join(["not scored"] * 5)
            lines.append(f"| {SHORT[wid]} `{wid}` | {cells} | {a['none_base']} | not scored |")
            continue
        confirm = a["confirm_with_checker"]
        marked = confirm["agree"] + confirm["disagree"]
        to_confirm = (
            f"{confirm['agree']} / {confirm['checker_agrees']} of {marked}" if marked else "none"
        )
        lines.append(
            f"| {SHORT[wid]} `{wid}` | {a['label']} | {a['label_funded']} | {a['label_short']} "
            f"| {a['checker']} | {a['checker_funded']} | {a['none_base']} | {to_confirm} |"
        )
    one_plan = sum(s[wid]["none_one_plan_only"] for wid in RULE_IDS)
    scored = [wid for wid in RULE_IDS if wid not in UNSCORED]
    lines += [
        "",
        "The bridge to Social Security is not scored: no label states it. The benchmark's "
        "BR label is followed below with the earlier rule.",
        "",
        f"A rule is None on one plan and not the other on {one_plan} records (None depends "
        "only on plan facts).",
        "",
        "## The optimized plan's statuses",
        "",
        "| Rule | Resolved | Remaining | New | Absent | Funded only: resolved / remaining / new |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for wid in RULE_IDS:
        st, sf = s[wid]["statuses"], s[wid]["statuses_funded"]
        lines.append(
            f"| {SHORT[wid]} `{wid}` | {st['resolved']} | {st['remaining']} | {st['new']} "
            f"| {st['absent']} | {sf['resolved']} / {sf['remaining']} / {sf['new']} |"
        )
    lines += ["", *_paths_and_proxies()]
    lines += [
        "## Against the label",
        "",
        "How each label class falls: the base plans the rule finds the weakness in, does "
        "not, or is None on.",
        "",
        "| Rule | " + " | ".join(LABEL_CLASSES) + " |",
        "|---|" + "---|" * len(LABEL_CLASSES),
    ]
    for wid in scored:
        cells = []
        for c in LABEL_CLASSES:
            f = s[wid]["by_label_class"][c]
            total = f["present"] + f["absent"] + f["none"]
            cells.append(
                ""
                if not total
                else f"{f['present']} present, {f['absent']} absent, {f['none']} None"
            )
        lines.append(f"| {SHORT[wid]} `{wid}` | " + " | ".join(cells) + " |")
    lines += ["", "Where the rule and the label disagree (base value; short records marked):", ""]
    for wid in scored:
        entries = s[wid]["disagree_label"]
        extra = [e for e in entries if e["rule"]]
        missed = [e for e in entries if not e["rule"]]
        lines.append(
            f"- **{SHORT[wid]}:** found where the label does not expect it: "
            f"{_records(extra, wid)}. Not found where the label expects it: "
            f"{_records(missed, wid)}."
        )
    lines += [
        "",
        "## Against the checker",
        "",
        "| Rule | Both find it | Rule only | Checker only | Neither |",
        "|---|---:|---:|---:|---:|",
    ]
    for wid in scored:
        v = s[wid]["vs_checker"]
        lines.append(
            f"| {SHORT[wid]} `{wid}` | {v['both']} | {v['rule_only']} | {v['checker_only']} "
            f"| {v['neither']} |"
        )
    lines += ["", "Where they disagree (base value; short records marked):", ""]
    for wid in scored:
        entries = s[wid]["disagree_checker"]
        mine = [e for e in entries if e["rule"]]
        theirs = [e for e in entries if not e["rule"]]
        lines.append(
            f"- **{SHORT[wid]}:** rule only: {_records(mine, wid)}. Checker only: "
            f"{_records(theirs, wid)}."
        )
    lines += [
        "",
        "## Values",
        "",
        "Over the plans each rule measures (not None): how many, how many at 0, the "
        "quartiles, and the smallest value found present and the largest found absent. "
        "SR and BR in percent, RM in points, the rest in years.",
        "",
        "| Rule | Plan | Measured | At 0 | Min | Q1 | Median | Q3 | Max | Present "
        "| Smallest present | Largest absent |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for wid in RULE_IDS:
        d = distributions(rows, wid)
        for plan in PLANS:
            q = d[plan]
            if not q["measured"]:
                lines.append(f"| {SHORT[wid]} | {plan} | 0 | | | | | | | 0 | | |")
                continue
            cells = [_value(wid, q[k]) for k in ("min", "q1", "median", "q3", "max")]
            ends = [
                "" if q[k] is None else _value(wid, q[k]) for k in ("present_min", "absent_max")
            ]
            lines.append(
                f"| {SHORT[wid]} | {plan} | {q['measured']} | {q['zero']} | "
                + " | ".join(cells)
                + f" | {q['present']} | "
                + " | ".join(ends)
                + " |"
            )
    triggers = rmd_triggers(rows)
    lines += [
        "",
        "## RMD tax pressure's other triggers",
        "",
        "`claims.md` also counts RMD tax pressure when RMDs reach the 24% bracket or an "
        "IRMAA tier. Both are read on the first RMD years, the years the rule reads: "
        "the 24% trigger fires when one of them has taxable income above the top of the "
        "bracket over the low step top (the 24% bracket or higher under the 2025 law), the "
        "IRMAA trigger when a year two years after one of them has an IRMAA tier. The rule "
        "keeps them out of its verdict: as branches they fire without the rise in rate the "
        'value measures, and the claim would read "still present" beside a value that says '
        "otherwise. They are reported here.",
        "",
    ]
    for plan in PLANS:
        t = triggers[plan]
        lines.append(
            f"- **{plan.capitalize()} plan:** the 24% trigger fires on {t['in_24']['fired']} "
            f"plans ({len(t['in_24']['rule_absent'])} where the rule finds no weakness), the "
            f"IRMAA trigger on {t['irmaa']['fired']} ({len(t['irmaa']['rule_absent'])})."
        )
    flips = triggers["verdicts_they_would_change"]
    lines += [
        f"- As verdict branches they would change {_count(len(flips['base']), 'base verdict')}"
        + (f" ({', '.join(flips['base'])})" if flips["base"] else "")
        + f" and {_count(len(flips['optimized']), 'optimized verdict')}"
        + (f" ({', '.join(flips['optimized'])})" if flips["optimized"] else "")
        + ".",
        "",
        *_br_section(rows),
        "## By record",
        "",
        "Each cell: the base value, then the optimized value (a * marks a weakness found), "
        "the status, the label (P present, A absent, - not listed) and the checker (yes, "
        "no, or data: needs data). For BR they are the benchmark's BR label and test, "
        "which the rule is not scored against. SR and BR in percent, RM in points, the "
        "rest in years.",
        "",
        "| Record | Need | " + " | ".join(SHORT[w] for w in RULE_IDS) + " |",
        "|---|---|" + "---|" * len(RULE_IDS),
    ]
    for r in answered:
        cells = []
        for wid in RULE_IDS:
            rule = r["rules"][wid]
            label = {"present": "P", "absent": "A"}.get(rule["label"].split(" ")[0], "-")
            checker = {True: "yes", False: "no"}.get(rule["checker"], "data")
            cells.append(
                f"{_measure(wid, rule['base'])} → {_measure(wid, rule['optimized'])}, "
                f"{rule['status']}, {label}, {checker}"
            )
        lines.append(f"| {r['record_id']} | {r['need']} | " + " | ".join(cells) + " |")
    if refused:
        lines += ["", "## Handed off", ""]
        for r in refused:
            lines.append(f"- {r['record_id']} ({r['status']}): {r['note']}")
    return "\n".join(lines) + "\n"


def _br_section(rows: list[dict]) -> list[str]:
    """The diagnostic section on the benchmark's BR label and the earlier rule."""
    br = br_diagnostic(rows)
    n, funded = br["records"], br["funded"]
    by_spec = br["by_spec"]
    listed = sorted(w for w, v in by_spec.items() if v["label"] != "not listed")
    present = [w for w in listed if by_spec[w]["label"].startswith("present")]
    others = [w for w in by_spec if w not in listed]
    v, ids = br["vs_rule"], br["vs_rule_records"]
    lines = [
        "## The benchmark's BR test",
        "",
        f"The benchmark's BR label ({', '.join(present)}) and the light checker describe "
        "a different weakness from the interim rule of the same name: a claim made early "
        "although a later claim would pay. The earlier rule (interim-0.1), kept here as a "
        "diagnostic, finds a claim still to come, made early, by a claimant who lives in "
        "the plan to old age. The two rarely meet: the interim rule flags a long, costly "
        "bridge on a plan with shortfall risk, while BR asks for a longer one.",
        "",
        f"- **The earlier rule** matches the label on {br['label']} of {n} base plans "
        f"({br['label_funded']} of {funded} funded, {br['label_short']} of {n - funded} "
        f"short) and the checker on {br['checker']}. It finds the claim on {br['present']} "
        f"and is None on {br['none']}.",
        f"- **Against the interim rule:** both find a weakness on {v['both']}"
        + (f" ({', '.join(ids['both'])})" if ids["both"] else "")
        + f"; the earlier rule only on {v['earlier_only']}"
        + (f" ({', '.join(ids['earlier_only'])})" if ids["earlier_only"] else "")
        + f"; the interim rule only on {v['rule_only']}; neither on {v['neither']}.",
        *_where_both(br["earlier_claim_dropped"]),
        "",
        "| Spec | Label | Records | Checker finds it | Earlier rule finds it "
        "| Interim rule finds it |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for w in listed:
        x = by_spec[w]
        lines.append(
            f"| {w} | {x['label']} | {x['records']} | {x['checker']} | {x['earlier']} "
            f"| {x['rule']} |"
        )
    if others:
        labels = sorted({by_spec[w]["label"] for w in others})
        total = {k: sum(by_spec[w][k] for w in others) for k in ("records", "checker")}
        total |= {k: sum(by_spec[w][k] for w in others) for k in ("earlier", "rule")}
        lines.append(
            f"| The other {len(others)} specs | {', '.join(labels)} | {total['records']} "
            f"| {total['checker']} | {total['earlier']} | {total['rule']} |"
        )
    return [*lines, ""]


def table_versions() -> dict:
    """The engine's and the scenario library's versions (`replay_table.engine_versions`)
    and the weakness library's."""
    from analyst_agent.weaknesses import INTERIM_LIBRARY_VERSION

    return engine_versions() | {"weaknesses": INTERIM_LIBRARY_VERSION}


def replay_table_check(rows: list[dict]) -> dict:
    """Whether each plan's probability of success is the one ``replay_table.json``
    records, for the same engine."""
    saved = json.loads((HERE / "replay_table.json").read_text())
    table = {r["record_id"]: r for r in saved["rows"] if r["status"] == "answered"}
    differ = [
        r["record_id"]
        for r in rows
        if r["status"] == "answered"
        and any(
            table.get(r["record_id"], {})
            .get(plan, {})
            .get("metrics", {})
            .get("probability_of_success")
            != r["success"][plan]
            for plan in PLANS
        )
    ]
    return {"engine": saved["versions"]["engine"], "differ": differ}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draws", type=int, default=8)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="rewrite weakness_table.md from weakness_table.json without simulating",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "weakness_table.json").read_text())
        (HERE / "weakness_table.md").write_text(
            _markdown(saved["rows"], saved["planning_date"], saved.get("versions"))
        )
        return 0
    from analyst_agent.config import Settings

    ids = records.record_ids(args.draws)
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(_one, ids))
    planning_date = Settings().planning_date
    (HERE / "weakness_table.json").write_text(
        json.dumps(
            {
                "planning_date": planning_date,
                "versions": table_versions(),
                "market_set": MARKET_SET,
                "workers": args.workers,
                "total_s": round(time.monotonic() - started, 1),
                "replay_table": replay_table_check(rows),
                "scores": {wid: scores(rows, wid) for wid in RULE_IDS},
                "br_diagnostic": br_diagnostic(rows),
                "rows": rows,
            },
            indent=1,
        )
        + "\n"
    )
    text = _markdown(rows, planning_date, table_versions())
    (HERE / "weakness_table.md").write_text(text)
    print(text.split("\n## What the rules read")[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
