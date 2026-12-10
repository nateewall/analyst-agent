"""What each of the plan owner's decisions of 2026-12-09 and 2026-12-10 changed, record by
record.

MVP1 step 3 (the committed tables at commit 8e1db67) ran Owl with the 2025 tax law
ending in 2032, held the optimized plan's ordinary income to what Owl's last linear
program charged, spent V0h's HSA down evenly from 65 (the whole balance over the years
left), let V0h's top-up draw all of the HSA before Roth, and replayed the base plan by
B0, which keeps HSA draws within each year's medical costs. The four decisions of
2026-12-09 changed the first four, and the decision of 2026-12-10 the fifth:

1. the income cap's target is the exact ordinary income of the plan's own flows
   (taxable Social Security by IRS Publication 915 on them);
2. the base assumes the 2025 tax law never expires (Owl still ends the senior bonus
   deduction after 2028);
3. V0h spends down only the HSA balance beyond what later years' medical costs will use;
4. the base plan, B0h, may draw the HSA for anything from 65, still last, with no floor;
5. from 65, V0h's top-up draws the HSA beyond the year's medical costs only after Roth.

For each MVP1 record this runs the engine's own code: Owl through `owl_engines` (its
need and optimum solves, under scenario library 0 for the 2032 law and the engine's
library for the new one), and the replay's functions (`replay.simulate`,
`replay.yearly`, `rule.replay_v`) with the rules varied by `dataclasses.replace`, on
the run's market set (``loop-v0``: 1,000 paths, seed 1001). The change is attributed in
steps, each on the previous step's settings:

- **step 3:** the 2032 law, Owl's charged target, the even floor, B0;
- **decision 2:** the law never expires (Owl solves again);
- **decision 1:** the exact target (the same Owl solve);
- **decision 3:** the floor beyond medical costs (the same solve);
- **decision 4:** the base plan by B0h;
- **decision 5:** V0h's top-up draws the HSA beyond medical costs after Roth (the same
  solve). This is the engine as it stands.

The first step is checked figure by figure against MVP1 step 3's ``replay_table.json``
(``--step3-table PATH``, or else read from commit 8e1db67 with ``git show``), and the
last against the current ``replay_table.json`` next to this file. The output records
each step's settings and the step-3 table's provenance (`settings`). Decisions 1 and 3
are also taken in the other order, to show how much the order matters. Decisions 1 to 4
are measured with the top-up order of their day (all of the HSA before Roth). Each
decision is also measured on the mean path (the single path of the rates the plan was
solved at): Owl's plans and federal tax under each law, the conversions the income cap
cuts at each target (under the floor beyond medical costs and the even one), the last
year of each floor, the base plan's unfunded years with HSA money left, and V0h's under
each top-up order. Decision 5 is also measured on every path: the paths on which the two
orders' draws differ by more than half a cent, and the paths on which a planned HSA draw
from 65 finds the HSA already empty (`hsa_emptied`). A money figure counts as changed
only by more than half a cent. Two checks run on every record: the HSA ends at zero on
every funded path of V0h from 65 under both floors, and B0h equals B0 bit for bit on
every path on which it never draws the HSA beyond the year's medical costs.
Writes ``decision_effects.json`` and ``decision_effects.md`` next to this file.

    OMP_NUM_THREADS=1 uv run --group owl python -m benchmark.mvp1.decision_effects \\
        [--workers 4] [--step3-table PATH]
    uv run python -m benchmark.mvp1.decision_effects --markdown-only

No model tokens; about thirty minutes on three workers.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import json
import statistics
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from . import records
from .convert import ConvertRefused, record_to_plan
from .replay_table import MARKET_SET, _versions_line, engine_versions, hsa_left_on
from .tax_check import base_effect, cap_effect, floor_effect, heirs, loop_exit

HERE = Path(__file__).resolve().parent
LAWS = ("2032", "never")
# Amounts are to the cent: two amounts within half a cent of each other are the same.
# Two orders of float operations can leave dollars apart by about 1e-11.
CENT = 0.005
MONEY_FIGURES = ("sustainable_spending", "median_net_to_heirs")
# V0h's top-up order from 65 (`Variant.hsa_beyond_medical_after_roth`): all of the HSA
# before Roth, or the HSA beyond the year's medical costs after Roth (since 2026-12-10).
TOP_UPS = {"before_roth": False, "after_roth": True}
# The steps, in order: what each one adds, then the law Owl solves under, the optimized
# plan's income target and HSA floor, the base plan's rule, and V0h's top-up order.
STEPS = {
    "step3": ("MVP1 step 3", "2032", "owl", "even", "B0", "before_roth"),
    "law": ("Decision 2: the law never expires", "never", "owl", "even", "B0", "before_roth"),
    "target": ("Decision 1: the exact target", "never", "exact", "even", "B0", "before_roth"),
    "floor": (
        "Decision 3: the floor beyond medical",
        "never",
        "exact",
        "beyond_medical",
        "B0",
        "before_roth",
    ),
    "base_hsa": (
        "Decision 4: the base plan's HSA",
        "never",
        "exact",
        "beyond_medical",
        "B0h",
        "before_roth",
    ),
    "hsa_order": (
        "Decision 5: the HSA after Roth (now)",
        "never",
        "exact",
        "beyond_medical",
        "B0h",
        "after_roth",
    ),
}
# Decisions 1 and 3 in the other order: the floor first, at Owl's charged target.
FLOOR_FIRST = ("never", "owl", "beyond_medical", "before_roth")
FINAL = "hsa_order"
# MVP1 step 3's committed replay table, which the first step is checked against, and the
# engine that made it (ADAPTER_VERSION 6, REPLAY_VERSION replay2-v0hr20261208).
STEP3_COMMIT = "8e1db67"
STEP3_TABLE = "benchmark/mvp1/replay_table.json"
STEP3_ENGINE = "owl-2026.11.19+adapter6+replay2-v0hr20261208"
# The replay's yearly detail arrays (`rule.replay_v`), each with the paths first.
DETAIL = (
    "success", "first_fail", "bequest_real", "gamma", "min_ratio", "empty_draws", "x_n",
    "w_n", "d_n", "spend_real", "bal_n", "tax_n", "O_n", "hsa_room_n", "med_n", "need_n",
    "funded_n", "rmd_n", "ss_n", "fak_n", "cgr_n", "magi2_n",
)  # fmt: skip


def settings() -> dict:
    """What each step ran under, for the output: the scenario library Owl solved in (by
    its version), the optimized plan's income target, V0h's HSA floor and top-up order,
    and the base plan's rule; and where the step-3 table it is checked against came from.
    Every step runs this engine's code; the 2032 law is scenario library 0
    (`study.library`)."""
    from analyst_agent.engines.owl import market
    from analyst_agent.engines.owl.replay import rule

    from . import study

    libraries = {"2032": study.LIBRARY_VERSION, "never": market.LIBRARY_VERSION}
    bases = {"B0": rule.B0.name, "B0h": rule.B0H.name}

    def one(law_name: str, target: str, floor: str, base: str | None, top_up: str) -> dict:
        row = {
            "library": libraries[law_name],
            "income_target": target,
            "hsa_floor": floor,
            "hsa_top_up": top_up,
        }
        return row if base is None else row | {"base_rule": bases[base]}

    steps = {step: one(*v[1:]) for step, v in STEPS.items()}
    law_name, target, floor, top_up = FLOOR_FIRST
    steps["floor_first"] = one(law_name, target, floor, None, top_up)
    return {
        "steps": steps,
        "step3_table": {
            "commit": STEP3_COMMIT,
            "path": STEP3_TABLE,
            "engine": STEP3_ENGINE,
            "library": study.LIBRARY_VERSION,
            "rules_revision": study.RULE_REVISION,
        },
    }


def step3_table(path: Path | None) -> dict | None:
    """MVP1 step 3's replay table: from ``path``, or else from git at `STEP3_COMMIT`
    (None when git cannot give it)."""
    if path is not None:
        return json.loads(path.read_text())
    try:
        shown = subprocess.run(
            ["git", "show", f"{STEP3_COMMIT}:{STEP3_TABLE}"],
            cwd=HERE, capture_output=True, text=True, check=True,
        )  # fmt: skip
    except (OSError, subprocess.CalledProcessError):
        return None
    return json.loads(shown.stdout)


@contextlib.contextmanager
def law(name: str):
    """Owl's base assumptions under one tax law: "never" is the engine's library, "2032"
    scenario library 0 as MVP1 step 3 ran it (`study.library`), for the code inside."""
    from analyst_agent.engines.owl import market

    from . import study

    if name == "never":
        yield
        return
    saved = market.owl_library
    market.owl_library = study.library
    try:
        yield
    finally:
        market.owl_library = saved


def _owl_side(engines, plan, *, income_targets: tuple[str, ...]) -> dict:
    """One law's Owl solve of a plan, and what the replay reads from it."""
    from analyst_agent.counterfactual import BASE, strategy_from_optimize
    from analyst_agent.engines.owl import market, replay
    from analyst_agent.placeholders import MARKET_SETS

    solution = engines.optimizer.optimize(plan, "s1")
    _, scenario_simulator = engines.counterfactual.for_plan(plan)
    core = scenario_simulator.core
    strategy = strategy_from_optimize(solution)
    scenario = engines.counterfactual.library().resolve(BASE)
    case = core.case_inputs(scenario)
    solved = core.solved_for(strategy)
    p = solved.plan
    target, tolerance = core.target(), core.success_tolerance()
    bank = engines.counterfactual.bank(plan, MARKET_SETS[MARKET_SET])
    N = int(p.N_n)
    g = np.asarray(p.gamma_n, float)[:N]
    years = np.asarray(p.year_n, int)[:N]
    need = solution.need
    # Owl's federal income tax a year, today's dollars: ordinary (its T_n carries the
    # penalty), capital gains and NIIT.
    federal = (p.T_n[:N] - p.P_n[:N] + p.U_n[:N] + p.J_n[:N]) / g
    return {
        "case": case,
        "plans": {t: replay.plan_inputs(p, income_target=t) for t in income_targets},
        "target": target,
        "tolerance": tolerance,
        "rates": market.paths(scenario, bank, case.N),
        "years": years,
        "owl_hsa": np.asarray(p.w_ijn[:, 3, :N], float).sum(axis=0) / g,
        "owl": {
            "need": "short" if need is not None and need.short else "funded",
            "objective": solution.objective,
            "objective_value": round(float(solved.objective_value), 2),
            "target": round(float(target), 2),
            "tolerance": tolerance,
            "estate": round(float(p.bequest), 2),
            "spending": round(float(p.g_n[0] / p.gamma_n[0]), 2),
            "conversions": round(
                float((np.asarray(p.x_in[:, :N], float).sum(axis=0) / g).sum()), 2
            ),
            "loop": loop_exit(str(p.convergenceType)),
            "federal": round(float(federal.sum()), 2),
            "federal_from_2032": round(float(federal[years >= 2032].sum()), 2),
        },
    }


def _federal(rows) -> dict:
    """The federal income tax (ordinary, capital gains, NIIT) of a plan's mean-path rows
    over the plan and from 2032, today's dollars."""
    each = [(r["year"], r["federal_tax"] + r["capital_gains_tax"] + r["niit"]) for r in rows]
    return {
        "plan": round(sum(v for _, v in each), 2),
        "from_2032": round(sum(v for y, v in each if y >= 2032), 2),
    }


def _sim(case, plan, variant, side) -> dict:
    """The seven figures of a plan by a rule on the run's paths, as the engine makes them
    (`replay.simulate`, at the engine's target and tolerance)."""
    from analyst_agent.engines.owl import replay

    out = replay.simulate(
        case, plan, target=side["target"], rates=side["rates"], tolerance=side["tolerance"],
        variant=variant,
    )  # fmt: skip
    return {"figures": dict(out.figures), "rescued": int(out.rescued.sum())}


def _hsa_left(case, plan, variant, side) -> dict:
    from analyst_agent.engines.owl import replay

    R = replay.rule_inputs(case, plan, side["target"])
    return hsa_left_on(R, side["rates"], variant, side["target"], side["tolerance"])


def _b0h_against_b0(side) -> dict:
    """B0 and B0h on every path at the target (`rule.replay_v` with its yearly detail):
    the paths on which B0h draws the HSA beyond a year's medical costs, and whether every
    other path is B0's bit for bit."""
    from analyst_agent.engines.owl import replay
    from analyst_agent.engines.owl.replay import rule

    R = replay.rule_inputs(side["case"], None, side["target"])
    b0 = rule.replay_v(R, side["rates"], rule.B0, rule.PRIMARY, detail=True)
    b0h = rule.replay_v(R, side["rates"], rule.B0H, rule.PRIMARY, detail=True)
    taxed = (b0h["hsa_taxed_n"] > 0).any(axis=1)
    keep = ~taxed
    same = all(np.array_equal(b0[k][keep], b0h[k][keep], equal_nan=True) for k in DETAIL)
    same &= all(
        np.array_equal(b0["taxes_n"][k][keep], b0h["taxes_n"][k][keep], equal_nan=True)
        for k in b0["taxes_n"]
    )
    return {"paths_taxing_hsa": int(taxed.sum()), "other_paths_identical": bool(same)}


def v0h(floor: str, top_up: str):
    """V0h with this HSA floor and top-up order (`TOP_UPS`): the engine's own rule when
    both are its own."""
    from analyst_agent.engines.owl.replay import rule

    after = TOP_UPS[top_up]
    if (floor, after) == (rule.V0H.hsa_spend_down, rule.V0H.hsa_beyond_medical_after_roth):
        return rule.V0H
    return dataclasses.replace(
        rule.V0H,
        name=f"V0h-{floor}-{top_up}",
        label=f"V0h with the HSA floor {floor} and the top-up order {top_up}",
        hsa_spend_down=floor,
        hsa_beyond_medical_after_roth=after,
    )


def hsa_emptied(P, out: dict) -> float:
    """The share of paths on which a planned HSA draw from 65 finds the HSA already
    empty: a year from the holder's 65 whose planned draw is above `rule.EMPTY` and whose
    start-of-year balance is at most that (``out`` is `rule.replay_v` with its detail).
    Under a spend-down floor `rule.replay_v` does not count this against the plan."""
    from analyst_agent.engines.owl.replay import rule

    N, n65 = int(P.N), int(P.n65)
    if n65 >= N:
        return 0.0
    planned = np.asarray(P.w_plan[3, n65:N]) > rule.EMPTY
    empty = out["bal_n"][:, 3, n65:N] <= rule.EMPTY
    return float((empty & planned[None, :]).any(axis=1).mean())


def paths_differ(w_a: np.ndarray, w_b: np.ndarray) -> np.ndarray:
    """Per path, whether two replays' draws (paths, accounts, years) differ by more than
    half a cent in some year and account."""
    return (np.abs(w_a - w_b) > CENT).any(axis=(1, 2))


def _top_up_paths(side) -> dict:
    """V0h at the exact target with the floor beyond medical costs under each top-up
    order, on every path (`rule.replay_v` with its yearly detail): the paths on which the
    two orders draw differently in some year (by more than half a cent), and under each
    order (and under the even floor, the order before 2026-12-10) the share of paths
    `hsa_emptied` counts."""
    from analyst_agent.engines.owl import replay
    from analyst_agent.engines.owl.replay import rule

    R = replay.rule_inputs(side["case"], side["plans"]["exact"], side["target"])
    runs = {
        top_up: rule.replay_v(
            R, side["rates"], v0h("beyond_medical", top_up), rule.PRIMARY, detail=True
        )
        for top_up in TOP_UPS
    }
    even = rule.replay_v(R, side["rates"], v0h("even", "before_roth"), rule.PRIMARY, detail=True)
    differ = paths_differ(runs["before_roth"]["w_n"], runs["after_roth"]["w_n"])
    return {
        "paths_differ": int(differ.sum()),
        "hsa_emptied": {
            "even_before_roth": hsa_emptied(R.P, even),
            **{top_up: hsa_emptied(R.P, out) for top_up, out in runs.items()},
        },
    }


def _one(rid: str) -> dict:
    from analyst_agent.config import Settings
    from analyst_agent.counterfactual import SolveFailed
    from analyst_agent.engines import CannotRepresent
    from analyst_agent.engines.owl import owl_engines, replay
    from analyst_agent.engines.owl.replay import rule

    spec, _ = records.split_id(rid)
    rec = records.record(rid)
    row: dict = {"record_id": rid, "spec": spec, "filing_status": rec["filing_status"]}
    try:
        plan = record_to_plan(rec, rid, spec=spec).plan
    except ConvertRefused as error:
        return row | {"status": "convert_refused", "note": str(error)}
    sides = {}
    try:
        for name, targets in (("2032", ("owl",)), ("never", ("owl", "exact"))):
            with law(name):
                engines = owl_engines(Settings())  # a fresh engine: no solve carries over
                sides[name] = _owl_side(engines, plan, income_targets=targets)
    except CannotRepresent as error:
        return row | {"status": error.reason_code, "note": str(error)}
    except SolveFailed as error:
        return row | {"status": "cannot_represent", "note": str(error)}

    base_rules = {"B0": rule.B0, "B0h": rule.B0H}
    paths: dict = {}
    for step, (_, law_name, target_kind, floor, base_rule, top_up) in STEPS.items():
        side = sides[law_name]
        case, plan_in = side["case"], side["plans"][target_kind]
        started = time.monotonic()
        optimized = _sim(case, plan_in, v0h(floor, top_up), side)
        base_key = (law_name, base_rule)
        base = next(
            (paths[s]["base"] for s, v in STEPS.items() if s in paths and (v[1], v[4]) == base_key),
            None,
        )
        if base is None:
            base = _sim(case, None, base_rules[base_rule], side)
        paths[step] = {"optimized": optimized, "base": base}
        paths[step]["wall_s"] = round(time.monotonic() - started, 2)
    law_name, target_kind, floor, top_up = FLOOR_FIRST
    side = sides[law_name]
    paths["floor_first"] = {
        "optimized": _sim(side["case"], side["plans"][target_kind], v0h(floor, top_up), side)
    }

    # The mean path. Decisions 1 to 4 with V0h's top-up order of their day (all of the
    # HSA before Roth). Decision 2: federal tax under each law, the optimized plan by the
    # step-3 rule (Owl's charged target, even floor) and the base plan by B0.
    mean: dict = {"federal": {}}
    for law_name in LAWS:
        side = sides[law_name]
        case, target = side["case"], side["target"]
        mean["federal"][law_name] = {
            "optimized": _federal(
                replay.yearly(
                    case, side["plans"]["owl"], target=target, variant=v0h("even", "before_roth")
                )
            ),
            "base": _federal(replay.yearly(case, None, target=target, variant=rule.B0)),
        }
    side = sides["never"]
    case, target, nu = side["case"], side["target"], side["case"].nu
    year0 = int(side["years"][0])
    # Decision 1: V0h at each target, against the same rule without its cap, with the
    # floor beyond medical costs and with the even floor (as in the steps).
    mean["income_cap"] = {}
    for floor in ("beyond_medical", "even"):
        variant = v0h(floor, "before_roth")
        uncapped = replay.yearly(
            case, side["plans"]["exact"], target=target,
            variant=dataclasses.replace(variant, name=f"{variant.name}-uncapped", income_cap=False),
        )  # fmt: skip
        capped = {
            t: replay.yearly(case, side["plans"][t], target=target, variant=variant)
            for t in ("owl", "exact")
        }
        effect = {t: cap_effect(capped[t], uncapped, nu, year0) for t in capped}
        effect["heirs_effect"] = round(heirs(capped["exact"], nu) - heirs(capped["owl"], nu), 2)
        mean["income_cap"][floor] = effect
    gap = side["plans"]["owl"].O_plan - side["plans"]["exact"].O_plan
    g = replay.rule_inputs(case, side["plans"]["exact"], target).P.gamma_plan[: case.N]
    k = int(np.argmax(np.abs(gap / g)))
    mean["income_cap"]["owl_target_vs_exact"] = {
        "max_year": round(float(abs(gap[k] / g[k])), 2),
        "signed": round(float(gap[k] / g[k]), 2),
        "year": year0 + k,
    }
    # Decision 3: V0h at the exact target under each floor.
    n65 = int(replay.rule_inputs(case, side["plans"]["exact"], target).P.n65)
    mean["floors"] = {
        floor: floor_effect(
            replay.yearly(
                case, side["plans"]["exact"], target=target, variant=v0h(floor, "before_roth")
            ),
            nu,
            side["owl_hsa"],
            n65,
        )  # fmt: skip
        for floor in ("even", "beyond_medical")
    }
    # Decision 4: the base plan by each rule.
    mean["base"] = {
        name: base_effect(replay.yearly(case, None, target=target, variant=variant), nu)
        for name, variant in base_rules.items()
    }
    # Decision 5: V0h at the exact target with the floor beyond medical costs under each
    # top-up order, by the measures `base_effect` takes of the base plan (the unfunded
    # years with HSA money left, the HSA taxed as ordinary income, the estate).
    mean["top_up"] = {
        top_up: base_effect(
            replay.yearly(
                case, side["plans"]["exact"], target=target, variant=v0h("beyond_medical", top_up)
            ),
            nu,
        )
        for top_up in TOP_UPS
    }
    # The HSA left at the end on funded paths (the even floor, and the engine's V0h), and
    # B0h against B0 path by path.
    hsa_left = {
        "V0h-even": _hsa_left(case, side["plans"]["exact"], v0h("even", "before_roth"), side),
        "V0h": _hsa_left(case, side["plans"]["exact"], rule.V0H, side),
        "B0": _hsa_left(case, None, rule.B0, side),
        "B0h": _hsa_left(case, None, rule.B0H, side),
    }
    return row | {
        "status": "answered",
        "owl": {law_name: sides[law_name]["owl"] for law_name in LAWS},
        "reaches_65": bool(n65 < case.N),
        "paths": paths,
        "mean_path": mean,
        "hsa_left": hsa_left,
        "b0h_against_b0": _b0h_against_b0(side),
        "top_up_paths": _top_up_paths(side),
    }


# checks against the replay tables ---------------------------------------------------


def reproduces(rows: list[dict], table: dict | None, step: str) -> dict | None:
    """Whether a step's figures equal a replay table's (``replay_table.json``), both
    plans, every figure, by record."""
    if table is None:
        return None
    theirs = {r["record_id"]: r for r in table["rows"] if r["status"] == "answered"}
    same, differ = 0, []
    for r in rows:
        if r["status"] != "answered":
            continue
        t = theirs.get(r["record_id"])
        ours = r["paths"][step]
        if t is not None and all(
            ours[plan]["figures"] == t[plan]["metrics"] for plan in ("optimized", "base")
        ):
            same += 1
        else:
            differ.append(r["record_id"])
    return {"same": same, "differ": differ}


# the report -------------------------------------------------------------------------


def _money(value: float) -> str:
    """Dollars, the sign first: "$1,675", "-$1,675", "$4.50"."""
    sign, value = ("-" if value < 0 else ""), abs(value)
    return sign + (f"${value:,.0f}" if value >= 10 else f"${value:,.2f}")


def _change(value: float) -> str:
    """A change in dollars, with its sign: "+$1,675", "-$1,675", "$0.00"."""
    return ("+" if value > 0 else "") + _money(value)


def _count(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def figures_same(a: dict, b: dict) -> bool:
    """Whether two simulations' figures are the same: money to the cent, the rest
    exactly."""
    return a.keys() == b.keys() and all(
        abs(a[k] - b[k]) <= CENT if k in MONEY_FIGURES else a[k] == b[k] for k in a
    )


def _fig(r: dict, step: str, plan: str, name: str = "probability_of_success") -> float:
    return r["paths"][step][plan]["figures"][name]


def _col(rows: list[dict], step: str, plan: str, name: str = "probability_of_success"):
    return [_fig(r, step, plan, name) for r in rows]


def _spread(values: list[float]) -> str:
    return (
        f"mean {statistics.fmean(values):.4f}, median {statistics.median(values):.3f}, "
        f"range {min(values):.3f} to {max(values):.3f}"
    )


def _moved(before: list[float], after: list[float], *, money: bool = False) -> str:
    """How a figure moved over the records: how many up and down, the mean change and the
    largest change either way. Money moves only by more than half a cent."""
    d = [a - b for a, b in zip(after, before, strict=True)]
    tol = CENT if money else 0.0
    up, down = sum(x > tol for x in d), sum(x < -tol for x in d)
    if not up and not down:
        return "unchanged on every record"

    def fmt(x: float) -> str:
        return _change(x) if money else f"{x:+.3f}"

    parts = []
    if up:
        parts.append(f"up on {_count(up, 'record')} (most {fmt(max(d))})")
    if down:
        parts.append(f"down on {_count(down, 'record')} (most {fmt(min(d))})")
    mean = _change(statistics.fmean(d)) if money else f"{statistics.fmean(d):+.5f}"
    return ", ".join(parts) + f", mean change over all records {mean}"


def _named(rows: list[dict], values: list[float]) -> str:
    """The records whose value is not 0, lowest first: "SR-5_r0 -0.004, ..."."""
    changed = sorted(
        ((r["record_id"], x) for r, x in zip(rows, values, strict=True) if x), key=lambda t: t[1]
    )
    return ", ".join(f"{rid} {x:+.3f}" for rid, x in changed) or "none"


def net_lines(rows: list[dict], start: str, end: str) -> list[str]:
    """Both plans at two steps: success, the optimized plan's gap over the base plan, and
    median heirs."""
    lines = []
    for plan, label in (("optimized", "Optimized plan (V0h)"), ("base", "Base plan")):
        lines.append(
            f"- {label}, success: step 3 {_spread(_col(rows, start, plan))}; now "
            f"{_spread(_col(rows, end, plan))}."
        )
    for step, label in ((start, "step 3"), (end, "now")):
        gap = [
            o - b
            for o, b in zip(_col(rows, step, "optimized"), _col(rows, step, "base"), strict=True)
        ]
        below = [r["record_id"] for r, x in zip(rows, gap, strict=True) if x < 0]
        lines.append(
            f"- Optimized minus base, {label}: mean {statistics.fmean(gap):+.4f}, median "
            f"{statistics.median(gap):+.3f}, max {max(gap):+.3f}; below the base on "
            f"{len(below)} of {len(rows)} records"
            + (f" ({', '.join(below)})" if below else "")
            + f", equal on {sum(x == 0 for x in gap)}."
        )
    for plan in ("optimized", "base"):
        a = _col(rows, start, plan, "median_net_to_heirs")
        b = _col(rows, end, plan, "median_net_to_heirs")
        lines.append(
            f"- Median heirs, {plan} plan (the median over records): step 3 "
            f"{_money(statistics.median(a))}, now {_money(statistics.median(b))}; "
            + _moved(a, b, money=True)
            + "."
        )
    return lines


def chain_table(rows: list[dict]) -> list[str]:
    lines = [
        "| Step | Optimized success, mean (median) | Change on the records "
        "| Base success, mean (median) | Change on the records | Optimized minus base, "
        "mean | Optimized below base |",
        "|---|---:|---|---:|---|---:|---:|",
    ]
    prev = None
    for step, (label, *_) in STEPS.items():
        o, b = _col(rows, step, "optimized"), _col(rows, step, "base")
        gap = [x - y for x, y in zip(o, b, strict=True)]
        if prev is None:
            co = cb = ""
        else:
            co = _moved(_col(rows, prev, "optimized"), o)
            cb = _moved(_col(rows, prev, "base"), b)
        lines.append(
            f"| {label} | {statistics.fmean(o):.4f} ({statistics.median(o):.3f}) | {co} "
            f"| {statistics.fmean(b):.4f} ({statistics.median(b):.3f}) | {cb} "
            f"| {statistics.fmean(gap):+.4f} | {sum(x < 0 for x in gap)} |"
        )
        prev = step
    return lines


def _owl(r: dict, law_name: str, key: str):
    return r["owl"][law_name][key]


def _maxspending(rows: list[dict]) -> list[dict]:
    """The records Owl solves for the most they can spend, under current law."""
    return [r for r in rows if _owl(r, "never", "objective") == "maxSpending"]


def _short_last_year(rows: list[dict], floor: str) -> list[dict]:
    """The plans solved for the most they can spend whose mean path, by V0h with this
    floor, is short in its last year."""
    return [
        r
        for r in _maxspending(rows)
        if r["mean_path"]["floors"][floor]["last_year"]["shortfall"] > 1.0
    ]


def _cut(r: dict, target: str, floor: str = "beyond_medical") -> dict:
    """The income cap's effect on a record's mean path, V0h with this floor at this
    target, against the same rule without its cap."""
    return r["mean_path"]["income_cap"][floor][target]


def _cuts(rows: list[dict], target: str, floor: str = "beyond_medical") -> list[dict]:
    return [r for r in rows if _cut(r, target, floor)["conversions_cut"] > 1.0]


def _cut_total(rows: list[dict], target: str, floor: str = "beyond_medical") -> float:
    """The cuts over the records `_cuts` counts (as `tax_check` sums them)."""
    return sum(_cut(r, target, floor)["conversions_cut"] for r in _cuts(rows, target, floor))


def brief(rows: list[dict]) -> list[str]:
    """One line a decision: what it changed, in the numbers that matter."""
    changed = {
        key: sum(_owl(r, "2032", key) != _owl(r, "never", key) for r in rows)
        for key in ("need", "objective", "loop")
    }
    conv = [_owl(r, "never", "conversions") - _owl(r, "2032", "conversions") for r in rows]
    fed = [
        r["mean_path"]["federal"]["never"]["optimized"]["plan"]
        - r["mean_path"]["federal"]["2032"]["optimized"]["plan"]
        for r in rows
    ]
    hsa_left = {
        name: sum(r["mean_path"]["base"][name]["unfunded_years_with_hsa_left"] for r in rows)
        for name in ("B0", "B0h")
    }
    reach = [r for r in rows if r["reaches_65"]]
    zero = all(
        r["hsa_left"][key]["max_nominal"] == 0.0
        for r in reach
        for key in ("V0h-even", "V0h")
        if r["hsa_left"][key]["funded"]
    )

    def success(a: str, b: str, plan: str) -> str:
        return _moved(_col(rows, a, plan), _col(rows, b, plan))

    return [
        f"- **Decision 2, the law never expires.** Owl's need status changed on "
        f"{_count(changed['need'], 'record')}, what it solves for on {changed['objective']}, "
        f"its loop exit on {changed['loop']}; its planned Roth conversions over the plan "
        f"changed by a median of {_change(statistics.median(conv))} (fewer on "
        f"{sum(x < -1 for x in conv)} records, more on {sum(x > 1 for x in conv)}); the "
        f"optimized plan's federal income tax over the plan on its mean path by a median of "
        f"{_change(statistics.median(fed))}. Optimized success: "
        + success("step3", "law", "optimized")
        + ". Base success: "
        + success("step3", "law", "base")
        + ".",
        f"- **Decision 1, the exact target.** On the mean path of V0h with the floor "
        f"beyond medical costs, the cap at Owl's charged target cut conversions "
        f"on {_count(len(_cuts(rows, 'owl')), 'record')} "
        f"({_money(_cut_total(rows, 'owl'))} in all), at the exact target on "
        f"{len(_cuts(rows, 'exact'))} ({_money(_cut_total(rows, 'exact'))}). With the even "
        f"floor: {len(_cuts(rows, 'owl', 'even'))} "
        f"({_money(_cut_total(rows, 'owl', 'even'))}) and "
        f"{len(_cuts(rows, 'exact', 'even'))} ({_money(_cut_total(rows, 'exact', 'even'))}). "
        "Optimized success, even floor: "
        + success("law", "target", "optimized")
        + "; floor beyond medical costs: "
        + success("floor_first", "floor", "optimized")
        + ".",
        f"- **Decision 3, the floor beyond medical costs.** Of the {len(_maxspending(rows))} "
        "plans solved for the most they can spend, short in their last year on the mean "
        f"path: {len(_short_last_year(rows, 'even'))} with the even floor, "
        f"{len(_short_last_year(rows, 'beyond_medical'))} with the new one. Optimized "
        "success: "
        + success("target", "floor", "optimized")
        + ". The HSA ends at zero on every funded path under both floors"
        + (" (checked)" if zero else " **except on some records: see below**")
        + f" on the {len(reach)} records whose HSA holder turns 65 within the plan.",
        "- **Decision 4, the base plan's HSA from 65.** Base success: "
        + success("floor", "base_hsa", "base")
        + ". Years the base plan's mean path does not fund while the HSA still holds money: "
        f"{hsa_left['B0']} under B0, {hsa_left['B0h']} under B0h.",
        "- **Decision 5, the HSA beyond medical costs after Roth.** Optimized success: "
        + success("base_hsa", "hsa_order", "optimized")
        + "; median heirs "
        + _moved(
            _col(rows, "base_hsa", "optimized", "median_net_to_heirs"),
            _col(rows, "hsa_order", "optimized", "median_net_to_heirs"),
            money=True,
        )
        + ". Records with more than 5% of paths on which a planned HSA draw from 65 finds "
        f"the HSA empty: {_emptied(rows, 'before_roth')} with the HSA before Roth, "
        f"{_emptied(rows, 'after_roth')} with the part beyond medical costs after Roth.",
    ]


def _decision_2(rows: list[dict]) -> list[str]:
    need = [r for r in rows if _owl(r, "2032", "need") != _owl(r, "never", "need")]
    became_short = [r["record_id"] for r in need if _owl(r, "never", "need") == "short"]
    became_funded = [r["record_id"] for r in need if _owl(r, "never", "need") == "funded"]
    objective = [r for r in rows if _owl(r, "2032", "objective") != _owl(r, "never", "objective")]
    same = [r for r in rows if r not in objective]
    loops: dict[tuple[str, str], int] = {}
    for r in rows:
        key = (_owl(r, "2032", "loop"), _owl(r, "never", "loop"))
        loops[key] = loops.get(key, 0) + 1

    def pct(values: list[float]) -> str:
        return (
            f"median {statistics.median(values):+.2%}, range {min(values):+.2%} to "
            f"{max(values):+.2%}"
        )

    def money(values: list[float]) -> str:
        return (
            f"median {_change(statistics.median(values))}, range {_change(min(values))} to "
            f"{_change(max(values))}"
        )

    def rel(r: dict, key: str) -> float:
        old = _owl(r, "2032", key)
        return (_owl(r, "never", key) - old) / abs(old) if old else 0.0

    lines = [
        "## Decision 2: the 2025 tax law never expires",
        "",
        "Owl's solves under each law, as the engine makes them (the need, then the "
        "optimum), and the federal income tax (ordinary, capital gains and NIIT) over the "
        "plan: in Owl's own plan, and on the mean path, the optimized plan by step 3's rule "
        "(Owl's charged target, even floor) and the base plan by B0.",
        "",
        f"- Need status changed on {_count(len(need), 'record')}: funded to short on "
        f"{len(became_short)} ({', '.join(became_short) or 'none'}), short to funded on "
        f"{len(became_funded)} ({', '.join(became_funded) or 'none'}).",
        f"- What Owl solves for changed on {_count(len(objective), 'record')}"
        + (
            ": "
            + ", ".join(
                f"{r['record_id']} {_owl(r, '2032', 'objective')} to "
                f"{_owl(r, 'never', 'objective')}"
                for r in objective
            )
            if objective
            else ""
        )
        + ".",
    ]
    for objective_name, label in (
        ("maxBequest", "The largest estate"),
        ("maxSpending", "The most the plan can spend"),
    ):
        group = [r for r in same if _owl(r, "never", "objective") == objective_name]
        if group:
            values = [rel(r, "objective_value") for r in group]
            lines.append(
                f"- {label} ({objective_name}, {_count(len(group), 'record')} solved for it "
                f"under both laws): {pct(values)}; higher on {sum(x > 0 for x in values)}, "
                f"lower on {sum(x < 0 for x in values)}."
            )
    target = [rel(r, "target") for r in rows]
    conv = [_owl(r, "never", "conversions") - _owl(r, "2032", "conversions") for r in rows]
    owl_fed = [_owl(r, "never", "federal") - _owl(r, "2032", "federal") for r in rows]
    fed = {
        who: [
            r["mean_path"]["federal"]["never"][who]["plan"]
            - r["mean_path"]["federal"]["2032"][who]["plan"]
            for r in rows
        ]
        for who in ("optimized", "base")
    }
    lines += [
        f"- The target every path is judged at: {pct(target)}; changed on "
        f"{_count(sum(abs(x) > 1e-9 for x in target), 'record')}.",
        f"- Owl's planned Roth conversions over the plan: {money(conv)}; more on "
        f"{sum(x > 1 for x in conv)}, fewer on {sum(x < -1 for x in conv)} records.",
        "- Owl's loop exit, 2032 law to current law: "
        + ", ".join(f"{a} to {b} {k}" for (a, b), k in sorted(loops.items()))
        + ".",
        f"- Federal income tax over the plan, Owl's own plan: {money(owl_fed)}; lower on "
        f"{sum(x < -1 for x in owl_fed)} records.",
        f"- The same on the mean path, optimized plan: {money(fed['optimized'])}; lower on "
        f"{sum(x < -1 for x in fed['optimized'])} records. Base plan: {money(fed['base'])}; "
        f"lower on {sum(x < -1 for x in fed['base'])}.",
        "- On the 1,000 paths, optimized success "
        + _moved(_col(rows, "step3", "optimized"), _col(rows, "law", "optimized"))
        + "; base success "
        + _moved(_col(rows, "step3", "base"), _col(rows, "law", "base"))
        + ".",
        "",
    ]
    return lines


def _decision_1(rows: list[dict]) -> list[str]:
    gap = {r["record_id"]: r["mean_path"]["income_cap"]["owl_target_vs_exact"] for r in rows}

    def line(floor: str, target: str, label: str) -> str:
        c = [_cut(r, target, floor)["conversions_cut"] for r in rows]
        return (
            f"  - At {label}: the cap cuts conversions on "
            f"{_count(len(_cuts(rows, target, floor)), 'record')}, "
            f"{_money(_cut_total(rows, target, floor))} in all; more than $100 on "
            f"{sum(x > 100 for x in c)}, more than $1,000 on {sum(x > 1000 for x in c)}, "
            f"more than $5,000 on {sum(x > 5000 for x in c)}."
        )

    off = sorted(rows, key=lambda r: -gap[r["record_id"]]["max_year"])
    lines = [
        "## Decision 1: the exact income-cap target",
        "",
        "Current law, the same Owl solve: the optimized plan by V0h at Owl's charged target "
        "and at the exact one, with the HSA floor beyond medical costs and with the even "
        "floor of the step-by-step table. On the mean path, each against the same "
        "rule without its cap; on the 1,000 paths, the step that changes only the target.",
        "",
        "- Owl's charged ordinary income differs from the exact by more than $50 in a year "
        f"on {sum(g['max_year'] > 50 for g in gap.values())} records; largest "
        + ", ".join(
            f"{r['record_id']} {_change(gap[r['record_id']]['signed'])} in "
            f"{gap[r['record_id']]['year']}"
            for r in off[:3]
        )
        + ".",
    ]
    for floor, label, before, after in (
        ("beyond_medical", "With the floor beyond medical costs (decision 3)",
         "floor_first", "floor"),
        ("even", "With the even floor (the order of the step-by-step table)", "law", "target"),
    ):  # fmt: skip
        effect = [_cut(r, "heirs_effect", floor) for r in rows]
        worst = sorted(
            _cuts(rows, "owl", floor), key=lambda r: -_cut(r, "owl", floor)["conversions_cut"]
        )
        success = [
            a - b
            for a, b in zip(
                _col(rows, after, "optimized"), _col(rows, before, "optimized"), strict=True
            )
        ]
        lines += [
            f"- {label}:",
            line(floor, "owl", "Owl's charged target"),
            line(floor, "exact", "the exact target"),
            "  - Largest cuts at Owl's charged target: "
            + (
                ", ".join(
                    f"{r['record_id']} {_money(_cut(r, 'owl', floor)['conversions_cut'])} "
                    f"(most in a year {_money(_cut(r, 'owl', floor)['max_year_cut'])} in "
                    f"{_cut(r, 'owl', floor)['year']}; exact target "
                    f"{_money(_cut(r, 'exact', floor)['conversions_cut'])})"
                    for r in worst[:4]
                )
                or "none"
            )
            + ".",
            "  - Estate on the mean path, exact target less Owl's: changed on "
            f"{_count(sum(abs(x) > 1 for x in effect), 'record')}, median "
            f"{_change(statistics.median(effect))}, range {_change(min(effect))} to "
            f"{_change(max(effect))}.",
            "  - On the 1,000 paths, optimized success "
            + _moved(_col(rows, before, "optimized"), _col(rows, after, "optimized"))
            + "; median heirs "
            + _moved(
                _col(rows, before, "optimized", "median_net_to_heirs"),
                _col(rows, after, "optimized", "median_net_to_heirs"),
                money=True,
            )
            + f". Records whose success changed: {_named(rows, success)}.",
        ]
    lines += [
        "- Why the even floor still cuts at the exact target: it draws HSA money Owl "
        "planned to keep, so less is drawn from the taxable account (or a surplus goes "
        "into it); the interest and dividends on the money left there raise ordinary "
        "income above Owl's plan, and the cap trims the next conversions. The floor beyond "
        "medical costs keeps back what later medical costs will use and spends only the "
        "rest, so it draws less early, and the effect nearly vanishes.",
        "",
    ]
    return lines


def _decision_3(rows: list[dict]) -> list[str]:
    spenders = _maxspending(rows)
    lines = [
        "## Decision 3: the HSA floor beyond medical costs",
        "",
        "Current law, the same Owl solve, the exact target: the optimized plan by V0h with "
        "the even floor (the whole balance over the years left) and with the floor beyond "
        "medical costs, both with the top-up drawing all of the HSA before Roth. The last "
        "year is the plan's last; Owl's planned HSA draw is in its own plan. The HSA left "
        "at the end under the floor beyond medical costs is the engine's V0h's.",
        "",
    ]
    for floor, label in (("even", "Even floor"), ("beyond_medical", "Beyond medical")):
        f = {r["record_id"]: r["mean_path"]["floors"][floor] for r in rows}
        short = sorted(
            _short_last_year(rows, floor),
            key=lambda r: f[r["record_id"]]["last_year"]["funded_share"],
        )
        below = [r for r in rows if f[r["record_id"]]["planned_hsa_years_below_owl"]]
        lines.append(
            f"- {label}, mean path: of the {_count(len(spenders), 'plan')} solved for the most "
            f"they can spend, {len(short)} are short in their last year"
            + (
                " ("
                + ", ".join(
                    f"{r['record_id']} {f[r['record_id']]['last_year']['funded_share']:.1%}"
                    for r in short
                )
                + ")"
                if short
                else ""
            )
            + "; the mean path is not funded on "
            f"{_count(sum(not v['mean_path']['funded'] for v in f.values()), 'record')}; a year "
            f"from 65 draws less from the HSA than Owl planned on {_count(len(below), 'record')}."
        )
    reach = [r for r in rows if r["reaches_65"]]
    for key, label in (("V0h-even", "Even floor"), ("V0h", "Beyond medical")):
        funded = [r["hsa_left"][key] for r in reach if r["hsa_left"][key]["funded"]]
        most = max((h["max_nominal"] for h in funded), default=0.0)
        lines.append(
            f"- {label}, 1,000 paths: on the {len(reach)} records whose HSA holder turns 65 "
            f"within the plan, the HSA left at the end on any funded path is at most "
            f"{_money(most)}."
        )
    success = [
        a - b
        for a, b in zip(
            _col(rows, "floor", "optimized"), _col(rows, "target", "optimized"), strict=True
        )
    ]
    lines += [
        "- On the 1,000 paths, optimized success "
        + _moved(_col(rows, "target", "optimized"), _col(rows, "floor", "optimized"))
        + "; median heirs "
        + _moved(
            _col(rows, "target", "optimized", "median_net_to_heirs"),
            _col(rows, "floor", "optimized", "median_net_to_heirs"),
            money=True,
        )
        + ".",
        f"- Records whose success changed: {_named(rows, success)}.",
        "",
    ]
    return lines


def _decision_4(rows: list[dict]) -> list[str]:
    lines = [
        "## Decision 4: the base plan's HSA for any use from 65",
        "",
        "Current law, the same paths: the base plan by B0 (HSA draws within each year's "
        "medical costs) and by B0h.",
        "",
    ]
    for name in ("B0", "B0h"):
        b = [r["mean_path"]["base"][name] for r in rows]
        short = [v for v in b if not v["mean_path"]["funded"]]
        taxed = [v for v in b if v["hsa_taxable_years"]]
        left = [v["unfunded_years_with_hsa_left"] for v in b]
        hsa = [r["hsa_left"][name] for r in rows if r["hsa_left"][name]["funded"]]
        lines.append(
            f"- {name}, mean path: not funded on {_count(len(short), 'record')}, "
            f"{sum(v['mean_path']['unfunded_years'] for v in short)} years in all; in "
            f"{sum(left)} of those years, on {_count(sum(x > 0 for x in left), 'record')}, the HSA "
            "still holds money at the year's end"
            + (f" (up to {_money(max(v['most_hsa_left'] for v in b))})" if any(left) else "")
            + f". HSA money taxed as ordinary income on {_count(len(taxed), 'record')}"
            + (f", {_money(sum(v['hsa_taxable'] for v in taxed))} in all" if taxed else "")
            + ". 1,000 paths: HSA left at the end on funded paths, median over records "
            f"{_money(statistics.median(h['median'] for h in hsa))}; more than $1,000 left "
            f"on {statistics.fmean(h['over_1k'] for h in hsa):.1%} of funded paths."
        )
    checks = [r["b0h_against_b0"] for r in rows]
    same_figures = sum(r["paths"]["base_hsa"]["base"] == r["paths"]["floor"]["base"] for r in rows)
    success = [
        a - b
        for a, b in zip(_col(rows, "base_hsa", "base"), _col(rows, "floor", "base"), strict=True)
    ]
    lines += [
        "- On the 1,000 paths, base success "
        + _moved(_col(rows, "floor", "base"), _col(rows, "base_hsa", "base"))
        + "; median heirs "
        + _moved(
            _col(rows, "floor", "base", "median_net_to_heirs"),
            _col(rows, "base_hsa", "base", "median_net_to_heirs"),
            money=True,
        )
        + ".",
        f"- Records whose success changed: {_named(rows, success)}.",
        f"- B0h draws the HSA beyond a year's medical costs on "
        f"{sum(c['paths_taxing_hsa'] for c in checks):,} of the {len(rows) * 1000:,} paths, "
        f"on {_count(sum(c['paths_taxing_hsa'] > 0 for c in checks), 'record')}. Every other path "
        f"is B0's bit for bit on {sum(c['other_paths_identical'] for c in checks)} of "
        f"{len(rows)} records. All seven figures equal B0's on {_count(same_figures, 'record')}.",
        "",
    ]
    return lines


def _emptied(rows: list[dict], key: str, share: float = 0.05) -> int:
    """The records with more than ``share`` of paths on which a planned HSA draw from 65
    finds the HSA empty, V0h under one top-up order (`hsa_emptied`)."""
    return sum(r["top_up_paths"]["hsa_emptied"][key] > share for r in rows)


def _decision_5(rows: list[dict]) -> list[str]:
    differ = [r["top_up_paths"]["paths_differ"] for r in rows]
    success = [
        a - b
        for a, b in zip(
            _col(rows, "hsa_order", "optimized"), _col(rows, "base_hsa", "optimized"), strict=True
        )
    ]
    heirs_moved = [
        a - b
        for a, b in zip(
            _col(rows, "hsa_order", "optimized", "median_net_to_heirs"),
            _col(rows, "base_hsa", "optimized", "median_net_to_heirs"),
            strict=True,
        )
    ]
    figures = sum(
        not figures_same(
            r["paths"]["hsa_order"]["optimized"]["figures"],
            r["paths"]["base_hsa"]["optimized"]["figures"],
        )
        for r in rows
    )
    lines = [
        "## Decision 5: the HSA beyond medical costs after Roth",
        "",
        "Decided on 2026-12-10. Current law, the same Owl solve, the exact target, the floor "
        "beyond medical costs: the optimized plan by V0h with the top-up drawing all of "
        "the HSA before Roth (taxable, pre-tax, HSA, Roth) and with the engine's order "
        "from 65 (taxable, pre-tax, the HSA within the year's medical costs, Roth, then "
        "the HSA beyond them). Before 65 the two are the same. The base plan is not "
        "changed.",
        "",
    ]
    for top_up, label in (("before_roth", "HSA before Roth"), ("after_roth", "After Roth")):
        v = [r["mean_path"]["top_up"][top_up] for r in rows]
        taxed = [x for x in v if x["hsa_taxable_years"]]
        left = [x["unfunded_years_with_hsa_left"] for x in v]
        lines.append(
            f"- {label}, mean path: not funded on "
            f"{_count(sum(not x['mean_path']['funded'] for x in v), 'record')}; unfunded "
            f"years with HSA money left at the year's end {sum(left)}; HSA money taxed as "
            f"ordinary income on {_count(len(taxed), 'record')}"
            + (f", {_money(sum(x['hsa_taxable'] for x in taxed))} in all" if taxed else "")
            + "."
        )
    mean_same = sum(
        r["mean_path"]["top_up"]["before_roth"] == r["mean_path"]["top_up"]["after_roth"]
        for r in rows
    )
    lines += [
        f"- The mean path's measures are the same under both orders on {mean_same} of "
        f"{len(rows)} records.",
        f"- On the 1,000 paths the two orders draw differently (by more than half a cent) "
        f"in some year on "
        f"{sum(differ):,} of the {len(rows) * 1000:,} paths, on "
        f"{_count(sum(x > 0 for x in differ), 'record')} (at most {max(differ)} on one).",
        "- A planned HSA draw from 65 that finds the HSA empty: the replay does not count it "
        "against the plan, because the floor spends the HSA down on purpose. Records with "
        "more than 5% of paths on which it happens: "
        f"{_emptied(rows, 'even_before_roth')} with the even floor, "
        f"{_emptied(rows, 'before_roth')} with the floor beyond medical costs and the HSA "
        f"before Roth, {_emptied(rows, 'after_roth')} with the part beyond medical costs "
        "after Roth.",
        "- Optimized success "
        + _moved(_col(rows, "base_hsa", "optimized"), _col(rows, "hsa_order", "optimized"))
        + "; median heirs "
        + _moved(
            _col(rows, "base_hsa", "optimized", "median_net_to_heirs"),
            _col(rows, "hsa_order", "optimized", "median_net_to_heirs"),
            money=True,
        )
        + f". All seven figures are the same on {_count(len(rows) - figures, 'record')}.",
        f"- Records whose success changed: {_named(rows, success)}.",
        "- Records whose median heirs changed: "
        + (
            ", ".join(
                f"{r['record_id']} {_change(x)}"
                for r, x in sorted(zip(rows, heirs_moved, strict=True), key=lambda t: -t[1])
                if abs(x) > CENT
            )
            or "none"
        )
        + ".",
        "",
    ]
    return lines


def _by_record(rows: list[dict]) -> list[str]:
    lines = [
        "## By record",
        "",
        "Success on the 1,000 paths. The optimized plan (V0h): at step 3, then after "
        "decisions 2 (law), 1 (target), 3 (floor) and 5 (top-up, now). The base plan: at "
        "step 3, after decision 2, and after decision 4 (now). Then the optimized plan's "
        "lead over the base plan, Owl's solve under each law (what it solved for, its "
        "loop exit), the cap's cut on the mean path at Owl's charged / the exact target "
        "(current law, V0h with the floor beyond medical costs), and, for a plan solved "
        "for the most it can spend, its last year on the mean path (the share of the need "
        "funded, even floor / beyond medical).",
        "",
        "| Record | V0h step 3 | Law | Target | Floor | Top-up | Base step 3 | Law | B0h "
        "| Lead step 3 / now | Owl solved for, 2032 / never | Owl's loop, 2032 / never "
        "| Cap cut, Owl's / exact | Last year, even / beyond |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|",
    ]
    for r in rows:
        o = [_fig(r, s, "optimized") for s in ("step3", "law", "target", "floor", FINAL)]
        b = [_fig(r, s, "base") for s in ("step3", "law", "base_hsa")]
        floors = r["mean_path"]["floors"]
        last = ""
        if _owl(r, "never", "objective") == "maxSpending":
            last = " / ".join(
                f"{floors[f]['last_year']['funded_share']:.1%}" for f in ("even", "beyond_medical")
            )
        lines.append(
            f"| {r['record_id']} | "
            + " | ".join(f"{x:.3f}" for x in o + b)
            + f" | {o[0] - b[0]:+.3f} / {_fig(r, FINAL, 'optimized') - b[2]:+.3f} "
            f"| {_owl(r, '2032', 'objective')} / {_owl(r, 'never', 'objective')} "
            f"| {_owl(r, '2032', 'loop')} / {_owl(r, 'never', 'loop')} "
            f"| {_cut(r, 'owl')['conversions_cut']:,.0f} / "
            f"{_cut(r, 'exact')['conversions_cut']:,.0f} "
            f"| {last} |"
        )
    return lines


def _markdown(saved: dict) -> str:
    rows = saved["rows"]
    answered = [r for r in rows if r["status"] == "answered"]
    refused = [r for r in rows if r["status"] != "answered"]
    checks = saved.get("checks") or {}
    lines = [
        "# What each decision of 2026-12-09 and 2026-12-10 changed",
        "",
        f"Owl plans pinned to {saved['planning_date']}; market set `{MARKET_SET}` (1,000 "
        "paths, seed 1001); written by `benchmark/mvp1/decision_effects.py`."
        + _versions_line(saved.get("versions")),
        "",
        "MVP1 step 3 ran Owl with the 2025 tax law ending in 2032, held the optimized "
        "plan's ordinary income to what Owl charged, spent its HSA down evenly from 65, "
        "let its top-up draw all of the HSA before Roth, and replayed the base plan with "
        "HSA draws capped at each year's medical costs. The four decisions of 2026-12-09 "
        "changed the first, second, third and last of these, and the decision of "
        "2026-12-10 the top-up. Their effects are measured in steps, each on the previous "
        "step's settings, so the steps add up to the change from step 3 to the engine now. "
        "Decisions 1 to 4 are measured with the top-up of their day:",
        "",
        "1. **Decision 2, the 2025 tax law never expires:** Owl solves each plan again "
        "under current law. Before, the brackets and the smaller standard deduction from "
        "before 2018 returned in 2032. The senior bonus deduction still ends after 2028.",
        "2. **Decision 1, the exact income-cap target:** the optimized plan's yearly "
        "ordinary income is held to the exact ordinary income of Owl's own planned flows "
        "(taxable Social Security by IRS Publication 915 on them), not to what Owl charged, "
        "which carried the taxable Social Security Owl fixed from its loop's previous "
        "iteration. Same Owl solve.",
        "3. **Decision 3, the HSA floor beyond medical costs:** from 65 the optimized plan "
        "spends down only the HSA balance beyond what the later years' medical costs will "
        "use, not the whole balance over the years left. Same Owl solve.",
        "4. **Decision 4, the base plan's HSA for any use from 65:** the base plan may draw "
        "all of its HSA from 65, still last, the part above the year's medical costs taxed "
        "as ordinary income, with no spend-down. Same paths.",
        "5. **Decision 5 (2026-12-10), the HSA beyond medical costs after Roth:** from 65 "
        "the optimized plan's top-up draws taxable, pre-tax, the HSA within the year's "
        "medical costs, Roth, and only then the HSA beyond them. Before, it drew all of "
        "the HSA before Roth, so a short year could spend the reserve the floor keeps back "
        "for later medical costs. Same Owl solve.",
        "",
        "Success is the share of the 1,000 paths on which the plan funds the target in "
        "every year (a path short by less than the solve's precision counts as funded). "
        "Money is in today's dollars. The mean path is the single path of the average rates "
        "the plan was solved at.",
        "",
    ]
    lines += _settings_lines(saved.get("settings"))
    if not answered:
        return "\n".join(lines + ["No record was answered."]) + "\n"
    n = len(answered)
    lines += [
        "## Headline",
        "",
        f"Records: {len(rows)}; answered {n}; handed off {len(refused)}.",
        "",
        "### Now against step 3",
        "",
    ]
    lines += net_lines(answered, "step3", FINAL)
    for key, which, label in (
        ("step3", "first", "step 3's committed replay table"),
        ("now", "last", "the current replay table"),
    ):
        c = checks.get(key)
        if c:
            lines.append(
                f"- The {which} step reproduces {label} on {c['same']} of {n} records, every "
                "figure of both plans"
                + (f" (differs: {', '.join(c['differ'])})" if c["differ"] else "")
                + "."
            )
    lines += ["", "### Each decision", ""]
    lines += brief(answered)
    lines += ["", "### Step by step", ""]
    lines += chain_table(answered)

    def mean_change(a: str, b: str) -> float:
        return statistics.fmean(
            x - y
            for x, y in zip(
                _col(answered, b, "optimized"), _col(answered, a, "optimized"), strict=True
            )
        )

    lines += [
        "",
        "In the other order, the floor first at Owl's charged target, the floor moves the "
        f"optimized plan's mean success by {mean_change('law', 'floor_first'):+.5f} and the "
        f"target then by {mean_change('floor_first', 'floor'):+.5f} (in the order above: "
        f"target {mean_change('law', 'target'):+.5f}, floor "
        f"{mean_change('target', 'floor'):+.5f}).",
        "",
    ]
    lines += _decision_2(answered)
    lines += _decision_1(answered)
    lines += _decision_3(answered)
    lines += _decision_4(answered)
    lines += _decision_5(answered)
    lines += _by_record(answered)
    if refused:
        lines += ["", "## Handed off", ""]
        for r in refused:
            lines.append(f"- {r['record_id']} ({r['status']}): {r['note']}")
    return "\n".join(lines) + "\n"


def _settings_lines(recorded: dict | None) -> list[str]:
    """What each step ran under, and where the step-3 table came from (`settings`)."""
    if not recorded:
        return []
    t = recorded["step3_table"]
    labels = {step: v[0] for step, v in STEPS.items()}
    labels["floor_first"] = "Decision 3 before decision 1 (the other order)"
    lines = [
        "The engine and scenario library named above are the last step's, the engine as "
        "it stands. Every step runs this engine's code; the 2032 law is scenario library "
        f"`{t['library']}` (`benchmark/mvp1/study.py`). The first step is checked against "
        f"MVP1 step 3's `{t['path']}` at commit {t['commit']}, made by engine "
        f"`{t['engine']}` under rules revision {t['rules_revision']}.",
        "",
        "| Step | Scenario library | Income target | V0h's HSA floor | V0h's HSA top-up "
        "| Base plan's rule |",
        "|---|---|---|---|---|---|",
    ]
    for step, v in recorded["steps"].items():
        lines.append(
            f"| {labels[step]} | `{v['library']}` | {v['income_target']} | {v['hsa_floor']} "
            f"| {v['hsa_top_up']} "
            f"| {v.get('base_rule', '(not replayed: optimized plan only)')} |"
        )
    return lines + [""]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--draws", type=int, default=8)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--step3-table",
        type=Path,
        default=None,
        help="MVP1 step 3's replay_table.json, to check the first step against (default: "
        f"read from commit {STEP3_COMMIT} with git)",
    )
    parser.add_argument(
        "--markdown-only",
        action="store_true",
        help="rewrite decision_effects.md from decision_effects.json without simulating",
    )
    args = parser.parse_args(argv)
    if args.markdown_only:
        saved = json.loads((HERE / "decision_effects.json").read_text())
        (HERE / "decision_effects.md").write_text(_markdown(saved))
        return 0
    from analyst_agent.config import Settings

    ids = records.record_ids(args.draws)
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(_one, ids))
    step3 = step3_table(args.step3_table)
    current_path = HERE / "replay_table.json"
    current = json.loads(current_path.read_text()) if current_path.exists() else None
    saved = {
        "planning_date": Settings().planning_date,
        "versions": engine_versions(),
        "settings": settings(),
        "market_set": MARKET_SET,
        "workers": args.workers,
        "total_s": round(time.monotonic() - started, 1),
        "checks": {
            "step3": reproduces(rows, step3, "step3"),
            "now": reproduces(rows, current, FINAL),
        },
        "rows": rows,
    }
    (HERE / "decision_effects.json").write_text(json.dumps(saved, indent=1) + "\n")
    text = _markdown(saved)
    (HERE / "decision_effects.md").write_text(text)
    print(text.split("\n## Decision 2")[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
