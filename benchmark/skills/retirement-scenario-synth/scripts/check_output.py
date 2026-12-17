#!/usr/bin/env python3
"""Check retirement-scenario-synth output before it goes to the sampler.

Usage:
    python scripts/check_output.py OUTPUT.md
    python scripts/check_output.py --params RECORD_PARAMS.yaml --label LABEL.yaml

OUTPUT.md holds the skill's three fenced YAML blocks (assumptions, record_params,
label). The script checks structure, the range language, field domains, references
and the label's slot rules. It does not check whether the claim fires: mccheck does.
Exit code 0 means no errors; warnings are printed but do not fail.

Claim codes are the hard-coded CLAIMS below, plus any scenario defined in
benchmark/scenarios/<CODE>.yaml (or the folder --scenarios DIR or $SCENARIO_KIT_SCENARIOS
names) whose code is not hard-coded: its id, its cells and the claim order (after the
hard-coded claims, by code) come from the definition file, read as plain YAML. The
hard-coded entries stay authoritative. Without the folder the script works on its own.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import yaml

sys.dont_write_bytecode = True

FIELDS = [
    "retirement_year",
    "planning_year",
    "birth_year",
    "spouse_birth_year",
    "ss_age",
    "state",
    "filing_status",
    "target_asset_mix",
    "salary",
    "salary_inflation_adjusted",
    "spouse_salary_share",
    "ss_income",
    "expenses",
    "health_expenses",
    "balance_pre",
    "basis_balance",
    "contribution_pre",
    "balance_roth",
    "contribution_roth",
    "backdoor_roth_available",
    "annuity_ok",
    "profit_share_percent",
    "match_percent",
    "balance_hsa",
    "contribution_hsa",
    "balance_taxable",
    "contributions_taxable",
    "inherited_ira_balance",
    "original_owner_birth_year",
    "original_owner_deceased_year",
]

CLAIMS = {
    "IV": "income_valley",
    "CU": "catch_up_gap",
    "BU": "bracket_usage",
    "TC": "capacity_room",
    "CC": "capacity_overflow",
    "SR": "shortfall_risk",
    "RM": "rmd_pressure",
    "RP": "roth_phaseout",
    "IN": "inherited_10yr",
    "EA": "early_access",
    "BR": "ss_bridge",
    "GI": "income_floor_gap",
    "LS": "low_savings_rate",
    "ES": "elevated_spending",
    "LB": "low_balance",
    "UB": "underfunded_bridge",
    "UE": "underfunded_early_retirement",
}
RIDE_ALONG = {"tax_torpedo", "irmaa_cross", "hsa_gap", "niit", "earnings_test", "median_shortfall"}
SCENARIO_IDS = set(CLAIMS.values()) | RIDE_ALONG
CELL_CLAIMS = {"LS", "ES", "LB", "UB", "UE"}  # the shortfall drivers: specs carry a household cell
YEAR_SYMBOLS = {
    "retirement_year",
    "claim_year",
    "rmd_start_year",
    "taxable_exhausted_year",
    "pretax_exhausted_year",
    "roth_exhausted_year",
    "age_59_5_year",
    "ten_year_deadline",
    "planning_year",
}

SCREEN_FUNCTIONS = {
    "age",
    "fra",
    "claim_year",
    "claim_factor",
    "implied_household_pia",
    "catch_up_amount",
    "deferral_limit",
    "earner_salary",
    "household_deferral_limit",
    "base_room",
    "catch_up_room",
    "magi_2026",
    "inherited_rmd",
    "runway_years",
    "need",
    "est_taxable_income",
    "est_magi",
    "deductions",
    "marginal_bracket",
    "switch_tax",
    "valley_years",
    "rmd_start_year",
    "projected_pre",
    "rmd_year_magi",
    "pretax_exhausted_year",
    "investable",
    "first_retired_year",
    "bridge_cost",
    "withdrawal_rate",
    "sustainable_rate",
    "funded_ratio",
    "hsa_limit",
    "age_59_5_year",
    "penalty_free_years",
    "owner_rmd_age",
    "owner_rmds_begun",
    "eligible_beneficiary",
    "ten_year_deadline",
    "roth_catch_up_required",
    "spouse_age",
    "pretax_limit",
    "required_roth_catch_up",
    "provisional_income",
    "taxable_ss",
    "taxable_exhausted_year",
    "guaranteed_coverage",
    "annuity_payout_rate",
    "savings_rate",
    "multiple_target",
    "salary_multiple",
    "balance_ratio",
    "spending_ratio",
    "savings_need_ratio",
    "bridge_years",
    "retirement_age",
    "median_depletion_year",
}
EXPR_WORDS = {
    "and",
    "or",
    "not",
    "True",
    "False",
    "None",
    "true",
    "false",
    "null",
    "min",
    "max",
    "floor",
    "ceil",
    "abs",
    "round",
    "p1",
    "p2",
    "if",
    "else",
}

MONEY = {
    "salary",
    "ss_income",
    "expenses",
    "health_expenses",
    "balance_pre",
    "basis_balance",
    "contribution_pre",
    "balance_roth",
    "contribution_roth",
    "balance_hsa",
    "contribution_hsa",
    "balance_taxable",
    "contributions_taxable",
    "inherited_ira_balance",
}
SHARES = {"spouse_salary_share", "profit_share_percent", "match_percent"}
YEARS = {
    "retirement_year",
    "planning_year",
    "birth_year",
    "spouse_birth_year",
    "original_owner_birth_year",
    "original_owner_deceased_year",
}
RANGE_KEYS = {"fixed", "uniform", "uniform_int", "choice", "from", "expr", "missing"}
EXTRA_KEYS = {"choice": {"weights"}, "from": {"times", "plus"}}

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
STRINGS = re.compile(r"'[^']*'|\"[^\"]*\"")


# ---------------------------------------------------------------- scenario definitions
# A scenario defined in benchmark/scenarios/<CODE>.yaml (scenario_kit) whose code is not
# hard-coded in CLAIMS is accepted from its definition file: CLAIMS gets "code: id" after the
# hard-coded claims (in code order), CELL_CLAIMS the code and DEFINED_CELLS its cells. A
# definition that gives a hard-coded code another id, or a hard-coded id another code, is
# ignored here (scenario_kit's lint reports it as an error). The files are read as plain YAML,
# never through the benchmark package, so the script runs on its own; without the folder only
# the hard-coded claims are known.

SCENARIOS_ENV = "SCENARIO_KIT_SCENARIOS"
PERSONA_CELL = {
    "working_single": "WS",
    "early_career_saver": "WS",
    "working_couple": "WM",
    "peak_earning_couple": "WM",
    "pre_retiree_single": "PS",
    "pre_retiree": "PM",
}
HARD_CLAIMS = dict(CLAIMS)
HARD_CELL_CLAIMS = frozenset(CELL_CLAIMS)
DEFINED_CELLS: dict[str, list[str]] = {}  # code -> cells, for the codes taken from definitions


def scenarios_dir(folder: str | None = None) -> Path | None:
    """The definitions folder: ``folder``, else $SCENARIO_KIT_SCENARIOS, else
    benchmark/scenarios next to this skill (None when this file sits elsewhere)."""
    if folder:
        return Path(folder)
    env = os.environ.get(SCENARIOS_ENV, "").strip()
    if env:
        return Path(env)
    parents = Path(__file__).resolve().parents
    return parents[3] / "scenarios" if len(parents) > 3 else None


def read_definitions(folder: Path | None) -> dict[str, dict]:
    """code -> {"id", "cells"} of each definition file in the folder, in file-name order (the
    first file wins a code). A file that does not parse, or has no two-letter code and id, is
    skipped; cells default to the personas' cells."""
    out: dict[str, dict] = {}
    if folder is None or not folder.is_dir():
        return out
    for path in sorted(folder.glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text())
        except (OSError, yaml.YAMLError):
            continue
        if not isinstance(data, dict):
            continue
        code, sid = data.get("code"), data.get("id")
        if not (isinstance(code, str) and re.fullmatch(r"[A-Z]{2}", code)):
            continue
        if not (isinstance(sid, str) and sid):
            continue
        cells = data.get("cells")
        if not isinstance(cells, list) or not cells:
            cells = []
            for persona in data.get("personas") or []:
                cell = PERSONA_CELL.get(persona)
                if cell and cell not in cells:
                    cells.append(cell)
        out.setdefault(code, {"id": sid, "cells": [str(c) for c in cells]})
    return out


def use_definitions(folder: Path | None = None) -> list[str]:
    """Reset CLAIMS, CELL_CLAIMS, SCENARIO_IDS and DEFINED_CELLS to the hard-coded lists, then
    add each definition in ``folder`` (default ``scenarios_dir()``) whose code and id are not
    hard-coded. Returns the codes added, in claim order."""
    CLAIMS.clear()
    CLAIMS.update(HARD_CLAIMS)
    CELL_CLAIMS.clear()
    CELL_CLAIMS.update(HARD_CELL_CLAIMS)
    DEFINED_CELLS.clear()
    taken = set(HARD_CLAIMS.values()) | RIDE_ALONG
    added = []
    defined = read_definitions(scenarios_dir() if folder is None else folder)
    for code, d in sorted(defined.items()):
        if code in HARD_CLAIMS or d["id"] in taken:
            continue
        CLAIMS[code] = d["id"]
        CELL_CLAIMS.add(code)
        DEFINED_CELLS[code] = d["cells"]
        taken.add(d["id"])
        added.append(code)
    SCENARIO_IDS.clear()
    SCENARIO_IDS.update(set(CLAIMS.values()) | RIDE_ALONG)
    return added


use_definitions()


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


def load_blocks(path: Path) -> list:
    text = path.read_text()
    blocks = re.findall(r"```(?:yaml|yml)?\s*\n(.*?)```", text, re.S)
    return [yaml.safe_load(b) for b in blocks]


def identifiers(expr: str) -> set[str]:
    return set(IDENT.findall(STRINGS.sub("", expr)))


def check_refs(where: str, expr: str, names: set[str], rep: Report) -> set[str]:
    used = identifiers(expr)
    unknown = used - names - SCREEN_FUNCTIONS - EXPR_WORDS
    for name in sorted(unknown):
        rep.error(f"{where}: unknown name '{name}' in \"{expr}\"")
    return used & names


def numeric(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def leaf_values(leaf: dict) -> list:
    """Concrete values a leaf can take, for domain checks (empty when computed)."""
    if "fixed" in leaf:
        return [leaf["fixed"]]
    if "uniform" in leaf or "uniform_int" in leaf:
        return list(leaf.get("uniform") or leaf.get("uniform_int"))
    if "choice" in leaf:
        return list(leaf["choice"])
    return []


def check_leaf(where: str, leaf, names: set[str], slot: int, rep: Report) -> set[str]:
    deps: set[str] = set()
    if not isinstance(leaf, dict):
        rep.error(f"{where}: must be a range mapping, got {leaf!r}")
        return deps
    kinds = RANGE_KEYS & leaf.keys()
    if len(kinds) != 1:
        rep.error(f"{where}: needs exactly one of {sorted(RANGE_KEYS)}, got {sorted(leaf)}")
        return deps
    kind = kinds.pop()
    extra = set(leaf) - {kind} - EXTRA_KEYS.get(kind, set())
    if extra:
        rep.error(f"{where}: unexpected keys {sorted(extra)}")
    value = leaf[kind]
    if kind in ("uniform", "uniform_int"):
        if not (isinstance(value, list) and len(value) == 2 and all(numeric(v) for v in value)):
            rep.error(f"{where}: {kind} needs [MIN, MAX] numbers; bounds are never expressions")
        else:
            if value[0] > value[1]:
                rep.error(f"{where}: min {value[0]} is above max {value[1]}")
            if kind == "uniform_int" and not all(float(v).is_integer() for v in value):
                rep.error(f"{where}: uniform_int bounds must be integers")
    elif kind == "choice":
        if not (isinstance(value, list) and value):
            rep.error(f"{where}: choice needs a non-empty list")
        weights = leaf.get("weights")
        if weights is not None:
            if not (isinstance(weights, list) and len(weights) == len(value or [])):
                rep.error(f"{where}: weights must match the choices one for one")
            elif any(not numeric(w) or w < 0 for w in weights) or abs(sum(weights) - 1) > 1e-6:
                rep.error(f"{where}: weights must be non-negative and sum to 1")
    elif kind == "from":
        if value not in names:
            rep.error(f"{where}: from '{value}' is not a field or helper")
        else:
            deps.add(value)
        mods = [k for k in ("times", "plus") if k in leaf]
        if len(mods) != 1:
            rep.error(f"{where}: from needs exactly one of times or plus")
        else:
            bounds = leaf[mods[0]]
            if not (
                isinstance(bounds, list) and len(bounds) == 2 and all(numeric(v) for v in bounds)
            ):
                rep.error(f"{where}: {mods[0]} needs [MIN, MAX] numbers")
            elif bounds[0] > bounds[1]:
                rep.error(f"{where}: {mods[0]} min is above max")
    elif kind == "expr":
        if not isinstance(value, str) or not value.strip():
            rep.error(f"{where}: expr needs a non-empty string")
        else:
            deps |= check_refs(where, value, names, rep)
    elif kind == "missing":
        if value is not True:
            rep.error(f"{where}: missing must be true")
        if slot != 8:
            rep.error(f"{where}: {{missing: true}} is allowed only in the P8 slot")
    return deps


def check_domain(field: str, leaf: dict, rep: Report) -> None:
    if not isinstance(leaf, dict):
        return
    for v in leaf_values(leaf):
        if v is None:
            if field not in (
                "original_owner_birth_year",
                "original_owner_deceased_year",
                "spouse_birth_year",
            ):
                rep.error(
                    f"fields.{field}: null is only for the owner years and spouse_birth_year"
                    " (use missing for P8)"
                )
            continue
        if field in MONEY and (not numeric(v) or v < 0):
            rep.error(f"fields.{field}: {v!r} must be a non-negative amount")
        elif field in SHARES and (not numeric(v) or not 0 <= v <= 1):
            rep.error(f"fields.{field}: {v!r} must be a share between 0 and 1")
        elif field == "ss_age" and (not numeric(v) or not 62 <= v <= 70):
            rep.error(f"fields.ss_age: {v!r} is outside 62 to 70")
        elif field == "target_asset_mix" and (not numeric(v) or not 2 <= v <= 7):
            rep.error(f"fields.target_asset_mix: {v!r} is outside 2 to 7")
        elif field == "filing_status" and v not in ("married", "single", "widowed"):
            rep.error(f"fields.filing_status: {v!r} is not married, single or widowed")
        elif field in (
            "salary_inflation_adjusted",
            "backdoor_roth_available",
            "annuity_ok",
        ) and not isinstance(v, bool):
            rep.error(f"fields.{field}: {v!r} must be true or false")
        elif field in YEARS and (not numeric(v) or not 1900 <= v <= 2130):
            rep.error(f"fields.{field}: {v!r} is not a plausible year")
        elif field == "state" and not (isinstance(v, str) and re.fullmatch(r"[A-Z]{2}", v)):
            rep.error(f"fields.state: {v!r} is not a two-letter code")
    if field in MONEY and "uniform" in leaf:
        lo, hi = leaf["uniform"] if len(leaf["uniform"]) == 2 else (0, 0)
        if numeric(hi) and 0 < hi < 100:
            rep.warn(f"fields.{field}: max {hi} looks like thousands; money is in dollars")


def find_cycle(graph: dict[str, set[str]]) -> list[str] | None:
    state: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> list[str] | None:
        state[node] = 1
        stack.append(node)
        for nxt in graph.get(node, ()):
            if state.get(nxt) == 1:
                return stack[stack.index(nxt) :] + [nxt]
            if state.get(nxt) is None:
                found = visit(nxt)
                if found:
                    return found
        stack.pop()
        state[node] = 2
        return None

    for node in graph:
        if state.get(node) is None:
            found = visit(node)
            if found:
                return found
    return None


def check_params(params, rep: Report) -> tuple[str | None, int | None, str | None]:
    if not isinstance(params, dict):
        rep.error("record_params: must be a mapping")
        return None, None, None
    for key in (
        "permutation",
        "claim",
        "persona",
        "as_of",
        "record_version",
        "fields",
        "constraints",
    ):
        if key not in params:
            rep.error(f"record_params: missing top-level key '{key}'")
    extra = set(params) - {
        "permutation",
        "claim",
        "persona",
        "as_of",
        "record_version",
        "helpers",
        "fields",
        "constraints",
    }
    if extra:
        rep.error(f"record_params: unexpected top-level keys {sorted(extra)}")
    if str(params.get("as_of")) != "2026-01":
        rep.error("record_params.as_of: must be 2026-01")

    perm = str(params.get("permutation", ""))
    # CODE-slot, or CODE-slot-CELL for the household-cell specs (CELL: WS, WM, PS, PM, PS-H ...;
    # a code taken from a definition may use any variant its cells list, such as PS-X)
    m = re.fullmatch(r"([A-Z]{2})-([1-8])(?:-(WS|WM|PS|PM)(-[A-Z]+)?)?", perm)
    code = slot = None
    if (
        not m
        or m.group(1) not in CLAIMS
        or (m.group(4) not in (None, "-H") and m.group(1) not in DEFINED_CELLS)
    ):
        rep.error(
            f"record_params.permutation: '{perm}' must be a claim code and slot, such as BU-1"
        )
    else:
        code, slot, cell, variant = m.group(1), int(m.group(2)), m.group(3), m.group(4)
        if code in CELL_CLAIMS:
            if not cell:
                rep.error(f"record_params.permutation: '{perm}' needs a cell, such as {code}-1-WS")
            elif slot in (4, 6):
                rep.error(f"record_params.permutation: {code} has no P{slot} spec")
            elif code in DEFINED_CELLS:
                if cell + (variant or "") not in DEFINED_CELLS[code]:
                    cells = ", ".join(DEFINED_CELLS[code]) or "none"
                    rep.error(
                        f"record_params.permutation: {code} has no cell {cell}{variant or ''}"
                        f" (its definition lists {cells})"
                    )
            elif variant and not (code == "ES" and cell in ("PS", "PM")):
                rep.error(f"record_params.permutation: '-H' is for ES on PS or PM only: '{perm}'")
        elif cell:
            rep.error(f"record_params.permutation: {code} specs carry no cell: '{perm}'")
        if params.get("claim") != CLAIMS[code]:
            rep.error(
                f"record_params.claim: '{params.get('claim')}'"
                f" does not match {code} ({CLAIMS[code]})"
            )

    helpers = params.get("helpers") or {}
    fields = params.get("fields") or {}
    if not isinstance(helpers, dict) or not isinstance(fields, dict):
        rep.error("record_params: helpers and fields must be mappings")
        return code, slot, perm
    for h in helpers:
        if not str(h).startswith("_"):
            rep.error(f"helpers.{h}: helper names start with '_'")
        if h in FIELDS:
            rep.error(f"helpers.{h}: a helper cannot share a field's name")
    missing_fields = [f for f in FIELDS if f not in fields]
    unknown_fields = [f for f in fields if f not in FIELDS]
    for f in missing_fields:
        rep.error(f"fields: missing field '{f}'")
    for f in unknown_fields:
        rep.error(f"fields: '{f}' is not one of the 30 record fields")
    if not missing_fields and not unknown_fields and list(fields) != FIELDS:
        rep.warn("fields: not in record order")

    names = set(fields) | set(helpers)
    graph: dict[str, set[str]] = {}
    for name, leaf in list(helpers.items()) + list(fields.items()):
        section = "helpers" if name in helpers else "fields"
        graph[name] = check_leaf(f"{section}.{name}", leaf, names, slot or 0, rep)
        if section == "fields":
            check_domain(name, leaf, rep)
    cycle = find_cycle(graph)
    if cycle:
        rep.error("record_params: reference cycle " + " -> ".join(cycle))

    referenced = set().union(*graph.values()) if graph else set()
    constraints = params.get("constraints") or []
    if not isinstance(constraints, list):
        rep.error("record_params.constraints: must be a list")
        constraints = []
    for i, c in enumerate(constraints):
        if not isinstance(c, str):
            rep.error(f"constraints[{i}]: must be an expression string")
            continue
        referenced |= check_refs(f"constraints[{i}]", c, names, rep)
    hidden = {"_" + f for f, leaf in fields.items() if isinstance(leaf, dict) and "missing" in leaf}
    for h in helpers:
        if h not in referenced and h not in hidden:
            rep.warn(f"helpers.{h}: never used")

    # Cross-field rules a sampler cannot repair.
    fs = params.get("fields") or {}
    if fs.get("filing_status") in ({"fixed": "single"}, {"fixed": "widowed"}):
        share = fs.get("spouse_salary_share")
        if isinstance(share, dict) and any(numeric(v) and v > 0 for v in leaf_values(share)):
            rep.error("fields.spouse_salary_share: must be 0 for single and widowed records")
    status = fs.get("filing_status")
    spouse = fs.get("spouse_birth_year")
    if status in ({"fixed": "single"}, {"fixed": "widowed"}) and spouse != {"fixed": None}:
        rep.error("fields.spouse_birth_year: must be {fixed: null} for single and widowed records")
    if status == {"fixed": "married"} and spouse == {"fixed": None}:
        rep.error("fields.spouse_birth_year: a married record needs the spouse's birth year")
    inh = fs.get("inherited_ira_balance")
    if inh == {"fixed": 0}:
        for f in ("original_owner_birth_year", "original_owner_deceased_year"):
            if fs.get(f) != {"fixed": None}:
                rep.error(f"fields.{f}: must be {{fixed: null}} when there is no inherited IRA")
    missing = [f for f, leaf in fs.items() if isinstance(leaf, dict) and "missing" in leaf]
    if slot == 8 and len(missing) != 1:
        rep.error(f"P8 needs exactly one field set to {{missing: true}}, found {len(missing)}")
    for f in missing:
        if "_" + f not in helpers:
            rep.warn(f"P8: draw the hidden value as helper '_{f}' so the household keeps the claim")
        readers = [n for n, deps in graph.items() if f in deps]
        readers += [
            f"constraints[{i}]"
            for i, c in enumerate(constraints)
            if isinstance(c, str) and f in identifiers(c)
        ]
        for r in readers:
            rep.error(f"{r}: reads the missing field '{f}'; point it at the helper '_{f}'")
    return code, slot, perm


def check_label(
    label, code: str | None, slot: int | None, perm: str | None, version, rep: Report
) -> None:
    if not isinstance(label, dict):
        rep.error("label: must be a mapping")
        return
    for key in (
        "plan_id_pattern",
        "record_version",
        "scenarios",
        "opportunities",
        "interactions",
        "difficulty",
        "traps",
        "expected_verdict",
    ):
        if key not in label:
            rep.error(f"label: missing key '{key}'")
    if perm and not str(label.get("plan_id_pattern", "")).startswith(perm + "-"):
        rep.error(f"label.plan_id_pattern: should start with '{perm}-'")
    if version is not None and label.get("record_version") != version:
        rep.error("label.record_version: must match record_params.record_version")

    scenarios = label.get("scenarios") or []
    ids = set()
    primaries = []
    for i, s in enumerate(scenarios):
        if not isinstance(s, dict):
            rep.error(f"label.scenarios[{i}]: must be a mapping")
            continue
        sid = s.get("id")
        ids.add(sid)
        if sid not in SCENARIO_IDS:
            rep.error(f"label.scenarios[{i}].id: '{sid}' is not a record claim or ride-along test")
        if s.get("role") not in ("primary", "secondary"):
            rep.error(f"label.scenarios[{i}].role: must be primary or secondary")
        if s.get("expected") not in ("present", "absent"):
            rep.error(f"label.scenarios[{i}].expected: must be present or absent")
        if "strength" in s and s["strength"] not in ("clear", "marginal"):
            rep.error(f"label.scenarios[{i}].strength: must be clear or marginal")
        if s.get("role") == "primary":
            primaries.append(s)
    if code and slot != 7 and (len(primaries) != 1 or primaries[0].get("id") != CLAIMS[code]):
        rep.error(f"label.scenarios: needs exactly one primary, '{CLAIMS[code]}'")
    if code and slot == 7 and not any(p.get("id") == CLAIMS[code] for p in primaries):
        rep.error(f"label.scenarios: P7 needs '{CLAIMS[code]}' as a primary")

    opps = label.get("opportunities") or []
    for i, o in enumerate(opps):
        if not isinstance(o, dict):
            rep.error(f"label.opportunities[{i}]: must be a mapping")
            continue
        if o.get("scenario") not in ids:
            rep.error(
                f"label.opportunities[{i}].scenario: '{o.get('scenario')}' is not in scenarios"
            )
        if not o.get("action"):
            rep.error(f"label.opportunities[{i}]: needs an action")
        years = o.get("years")
        if not (isinstance(years, list) and len(years) == 2):
            rep.error(f"label.opportunities[{i}].years: needs [START, END]")
        else:
            for y in years:
                if isinstance(y, int):
                    continue
                ym = re.fullmatch(r"([a-z_0-9]+)(?:\s*[+-]\s*\d+)?", str(y).strip())
                if not ym or (ym.group(1) not in YEAR_SYMBOLS and ym.group(1) != "birth_year"):
                    rep.error(
                        f"label.opportunities[{i}].years: '{y}' is not a year, a known symbol"
                        " or a symbol plus or minus a whole number of years"
                    )
        size = o.get("size_per_year")
        if size is not None and not (
            isinstance(size, list)
            and len(size) == 2
            and all(numeric(v) for v in size)
            and size[0] <= size[1]
        ):
            rep.error(f"label.opportunities[{i}].size_per_year: needs [MIN, MAX] with min <= max")

    for i, it in enumerate(label.get("interactions") or []):
        if not isinstance(it, dict) or it.get("type") not in (
            "competing",
            "sequencing",
            "reinforcing",
        ):
            rep.error(f"label.interactions[{i}]: type must be competing, sequencing or reinforcing")
        elif it.get("a") not in ids or it.get("b") not in ids:
            rep.error(f"label.interactions[{i}]: a and b must both be in scenarios")

    verdict = label.get("expected_verdict")
    if verdict not in ("accepted", "marginal", "needs_data"):
        rep.error("label.expected_verdict: must be accepted, marginal or needs_data")
    if label.get("difficulty") not in (1, 2, 3):
        rep.error("label.difficulty: must be 1, 2 or 3")

    primary = primaries[0] if primaries else {}
    rules = {
        1: dict(verdict="accepted", expected="present", strength="clear", difficulty=1),
        2: dict(verdict="marginal", expected="present", strength="marginal", difficulty=2),
        3: dict(verdict="accepted", expected="absent", difficulty=3),
        6: dict(difficulty=3),
        7: dict(difficulty=2),
        8: dict(verdict="needs_data", difficulty=3),
    }.get(slot or 0, {})
    if "verdict" in rules and verdict != rules["verdict"]:
        rep.error(f"label.expected_verdict: P{slot} expects '{rules['verdict']}'")
    if "expected" in rules and primary.get("expected") != rules["expected"]:
        rep.error(f"label.scenarios: P{slot} primary should be expected: {rules['expected']}")
    if "strength" in rules and primary.get("strength") != rules["strength"]:
        rep.error(f"label.scenarios: P{slot} primary should be strength: {rules['strength']}")
    if "difficulty" in rules and label.get("difficulty") != rules["difficulty"]:
        rep.error(f"label.difficulty: P{slot} expects {rules['difficulty']}")
    if slot in (3, 8) and opps:
        rep.error(f"label.opportunities: P{slot} must be empty")
    if slot == 7 and not label.get("interactions"):
        rep.error("label.interactions: P7 needs the interaction entry")


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("output", nargs="?", help="markdown file with the three YAML blocks")
    ap.add_argument("--params", help="record_params YAML file")
    ap.add_argument("--label", help="label YAML file")
    ap.add_argument(
        "--scenarios",
        metavar="DIR",
        help="scenario definitions for codes CLAIMS does not hard-code (default "
        "$SCENARIO_KIT_SCENARIOS, else benchmark/scenarios)",
    )
    args = ap.parse_args()
    if args.scenarios:
        use_definitions(Path(args.scenarios))
    rep = Report()

    try:
        if args.output:
            blocks = load_blocks(Path(args.output))
            if len(blocks) != 3:
                print(f"ERROR: expected 3 YAML blocks, found {len(blocks)}")
                return 1
            assumptions, params, label = blocks
            if (
                not (isinstance(assumptions, list) and all(isinstance(a, str) for a in assumptions))
                and assumptions is not None
            ):
                rep.error("assumptions: must be a list of strings")
        elif args.params and args.label:
            params = yaml.safe_load(Path(args.params).read_text())
            label = yaml.safe_load(Path(args.label).read_text())
        else:
            ap.error("give OUTPUT.md, or both --params and --label")
            return 2
    except yaml.YAMLError as exc:
        print(f"ERROR: YAML does not parse: {exc}")
        return 1

    code, slot, perm = check_params(params, rep)
    version = params.get("record_version") if isinstance(params, dict) else None
    check_label(label, code, slot, perm, version, rep)

    for w in rep.warnings:
        print(f"WARN:  {w}")
    for e in rep.errors:
        print(f"ERROR: {e}")
    if rep.errors:
        print(f"{len(rep.errors)} error(s)")
        return 1
    print(f"OK: {perm or 'output'} passes structure checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
