#!/usr/bin/env python3
"""Build every expressible benchmark range spec from the retirement-scenario-synth catalog.

Reads the P1 dials and constraints from references/claims.md and the P7 blocks from
references/composites.md and applies each slot's settings (as the catalog's slot notes
describe them). The definition-driven scenarios (benchmark/scenarios/<CODE>.yaml, such as the
five shortfall drivers) are built per household cell from the cell blocks and composite blocks
in the other references/*.md files (shortfall.md for those five): P1, P2, P3 and P8 for every
cell of the definition that has a block, P5 on the definition's P5 cell, and P7 where the
definition lists a composite on the cell. The test id, P5 cell, P8 field (and its per-cell
overrides) and the label's secondary scenarios come from the definition. It writes one Markdown
file per permutation with the skill's three YAML blocks, plus separate record_params and label
YAML files, and validates each with scripts/check_output.py.

Usage: python build.py [--skill PATH] [--out DIR] [--only CODE]

--only CODE builds one code's specs (a claims.md claim such as IV, or a defined scenario such as
LB) and updates only that code's rows of manifest.csv; every other spec file and row stays as it
is. build_specs() is the same run for callers in Python (scenario_kit's build tool).
"""

from __future__ import annotations

import argparse
import copy
import csv
import re
import subprocess
import sys
from pathlib import Path

import yaml

sys.dont_write_bytecode = True
# Run as a script, this file's folder comes first on sys.path; the scenario definitions are
# read through the benchmark package at the repository root.
_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from benchmark.scenario_kit import definition as scenario_definition  # noqa: E402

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
HIGH_TAX_STATES = ["CA", "NY", "NJ", "OR", "MN"]
NO_TAX_STATES = ["TX", "FL", "NV", "WA", "TN"]

# P1 label content and P8 field per claim, from references/claims.md.
CLAIMS = {
    "IV": dict(
        test="income_valley",
        persona="newly_retired_couple",
        p8="balance_taxable",
        secondary=[
            {"id": "rmd_pressure", "role": "secondary", "expected": "present"},
            {
                "id": "tax_torpedo",
                "role": "secondary",
                "expected": "present",
                "note": "confirm with checker",
            },
        ],
        opps=[
            {
                "scenario": "income_valley",
                "action": "convert",
                "years": [2026, "taxable_exhausted_year"],
                "size_per_year": [40000, 90000],
            }
        ],
        interactions=[{"a": "income_valley", "b": "tax_torpedo", "type": "sequencing"}],
    ),
    "CU": dict(
        test="catch_up_gap",
        persona="pre_retiree",
        p8="contribution_pre",
        secondary=[],
        opps=[
            {
                "scenario": "catch_up_gap",
                "action": "raise_deferral",
                "years": [2026, "retirement_year"],
                "size_per_year": [5000, 11250],
                "note": "catch-up must be Roth when salary exceeds 150000 (2025 FICA wages)",
            }
        ],
        interactions=[],
    ),
    "BU": dict(
        test="bracket_usage",
        persona="widowed_retiree",
        p8="balance_roth",
        secondary=[],
        opps=[
            {
                "scenario": "bracket_usage",
                "action": "cap_pretax_at_boundary",
                "years": ["taxable_exhausted_year", "pretax_exhausted_year"],
                "size_per_year": [14000, 32000],
            }
        ],
        interactions=[],
    ),
    "TC": dict(
        test="capacity_room",
        persona="early_career_saver",
        p8="contributions_taxable",
        secondary=[],
        opps=[
            {
                "scenario": "capacity_room",
                "action": "raise_deferral",
                "years": [2026, "retirement_year"],
                "size_per_year": [6000, 14000],
            }
        ],
        interactions=[],
    ),
    "CC": dict(
        test="capacity_overflow",
        persona="peak_earning_couple",
        p8="contributions_taxable",
        secondary=[],
        opps=[
            {
                "scenario": "capacity_overflow",
                "action": "switch_deferrals_to_roth",
                "years": [2026, "retirement_year"],
                "size_per_year": [49000, 49000],
                "note": "tax paid from the taxable saving",
            }
        ],
        interactions=[],
    ),
    "SR": dict(
        test="shortfall_risk",
        persona="newly_retired_couple",
        p8="expenses",
        secondary=[],
        opps=[
            {
                "scenario": "shortfall_risk",
                "action": "reduce_spending",
                "years": [2026, "planning_year"],
                "size_per_year": [20000, 60000],
            }
        ],
        interactions=[],
    ),
    "RM": dict(
        test="rmd_pressure",
        persona="pre_retiree",
        p8="balance_pre",
        secondary=[],
        opps=[
            {
                "scenario": "rmd_pressure",
                "action": "convert",
                "years": ["claim_year", "rmd_start_year"],
                "size_per_year": [60000, 150000],
                "note": "to the 22% top",
            },
            {
                "scenario": "rmd_pressure",
                "action": "buy_qlac",
                "years": ["retirement_year + 1", "rmd_start_year"],
                "size_per_year": [100000, 210000],
                "note": "one-time premium of up to the QLAC limit; an alternative to conversions",
            },
        ],
        interactions=[],
    ),
    "RP": dict(
        test="roth_phaseout",
        persona="high_earner_single",
        p8="salary",
        secondary=[],
        opps=[
            {
                "scenario": "roth_phaseout",
                "action": "backdoor_roth",
                "years": [2026, "retirement_year"],
                "size_per_year": [7500, 7500],
            }
        ],
        interactions=[],
    ),
    "IN": dict(
        test="inherited_10yr",
        persona="inheritance_received",
        p8="original_owner_birth_year",
        secondary=[],
        opps=[
            {
                "scenario": "inherited_10yr",
                "action": "spread_distributions",
                "years": [2026, "ten_year_deadline"],
                "size_per_year": [70000, 140000],
            }
        ],
        interactions=[],
    ),
    "EA": dict(
        test="early_access",
        persona="early_retiree",
        p8="balance_taxable",
        secondary=[],
        opps=[
            {
                "scenario": "early_access",
                "action": "sepp_72t",
                "years": ["taxable_exhausted_year", "age_59_5_year"],
                "size_per_year": [40000, 110000],
            }
        ],
        interactions=[],
    ),
    "BR": dict(
        test="ss_bridge",
        persona="newly_retired_couple",
        p8="ss_income",
        secondary=[],
        opps=[
            {
                "scenario": "ss_bridge",
                "action": "delay_claim",
                "years": ["claim_year", "birth_year + 70"],
                "note": "delay to 70 and bridge from taxable, then pre-tax",
            }
        ],
        interactions=[],
    ),
    "GI": dict(
        test="income_floor_gap",
        persona="single_retiree",
        p8="ss_income",
        secondary=[],
        opps=[
            {
                "scenario": "income_floor_gap",
                "action": "buy_income_annuity",
                "years": [2026, 2026],
                "size_per_year": [6000, 25000],
                "note": (
                    "inflation-adjusted income bought in the first retired year;"
                    " claim Social Security at 70 first if claiming earlier"
                ),
            }
        ],
        interactions=[],
    ),
}
WORKING = {"CU", "TC", "CC", "RM", "RP", "IN", "EA"}


# The definition-driven scenarios (benchmark/scenarios/), built per household cell from the
# cell blocks of references/*.md. Opportunities and interactions live in each cell's catalog
# block; the rest of a cell spec's settings come from its definition. Ordered as
# scripts/check_output.py's CLAIMS, then any other by code (the five shortfall drivers: LS, ES,
# LB, UB, UE).
def load_definitions():
    """``(DEFINITIONS, DEFINED, SHORTFALL)`` from the scenario definitions as they are now:
    code -> definition, the definitions in build order, and each one's build settings."""
    definitions = scenario_definition.load_all()
    claim_order = list(scenario_definition.validator_claims())
    defined = sorted(
        definitions.values(),
        key=lambda d: (
            claim_order.index(d.code) if d.code in claim_order else len(claim_order),
            d.code,
        ),
    )
    shortfall = {
        d.code: dict(
            test=d.id,
            p8=d.slots.P8,
            p5=d.slots.P5,
            p8_cell={cell: o.p8 for cell, o in d.cell_options.items() if o.p8},
            secondary=[s.label() for s in d.secondary],
            opps=[],
            interactions=[],
        )
        for d in defined
    }
    return definitions, defined, shortfall


DEFINITIONS, DEFINED, SHORTFALL = load_definitions()
MONEY_SCALE = [
    "salary",
    "ss_income",
    "expenses",
    "health_expenses",
    "balance_pre",
    "balance_roth",
    "balance_taxable",
    "balance_hsa",
    "inherited_ira_balance",
    "contributions_taxable",
]


# ---------------------------------------------------------------- catalog loading


def load_catalog(skill: Path):
    """The catalog: claims.md's P1 dials by code and the cell blocks of the other references
    files by (code, cell); and the P7 blocks, composites.md's by claim code and the other files'
    composite blocks by (code, cell)."""
    text = (skill / "references" / "claims.md").read_text()
    out = {}
    for sec in re.split(r"\n## ", text)[1:]:
        code = sec.split()[0]
        blocks = re.findall(r"```yaml\n(.*?)```", sec, re.S)
        dials = yaml.safe_load(blocks[0]) or {}
        cons = yaml.safe_load(blocks[1]) or []
        out[code] = dict(
            helpers=dials.get("helpers") or {}, fields=dials.get("fields") or {}, constraints=cons
        )
    comp = {}
    for b in re.findall(
        r"```yaml\n(.*?)```", (skill / "references" / "composites.md").read_text(), re.S
    ):
        d = yaml.safe_load(b)
        if isinstance(d, dict) and "claim" in d:
            comp[d["claim"]] = d
    seen = {}
    for path in sorted((skill / "references").glob("*.md")):
        if path.name in ("claims.md", "composites.md"):
            continue
        for b in re.findall(r"```yaml\n(.*?)```", path.read_text(), re.S):
            try:
                d = yaml.safe_load(b)
            except yaml.YAMLError as e:
                raise ValueError(f"{path}: a yaml block does not parse ({e})") from e
            if isinstance(d, dict) and "claim" in d and "partner" in d and "cell" in d:
                key, where = (d["claim"], d["cell"]), comp
            elif isinstance(d, dict) and "code" in d and "cell" in d:
                key, where = (d["code"], d["cell"]), out
            else:
                continue
            kind = "composite" if where is comp else "cell block"
            if (kind, key) in seen:
                raise ValueError(f"{path}: {kind} {key} is also in {seen[(kind, key)]}")
            seen[(kind, key)] = path.name
            d["_file"] = path.name  # for the assumptions; no top-level block key starts with _
            where[key] = d
    return out, comp


# ---------------------------------------------------------------- spec helpers


class Spec:
    def __init__(self, code, slot, cat, cell=None):
        self.code, self.slot, self.cell = code, slot, cell
        if cell:
            self.meta = SHORTFALL[code]
            self.persona = cat["persona"]
            base = cat["p1"]
            where = f"the {code} {cell} P1 dials in references/{cat['_file']}"
        else:
            self.meta = CLAIMS[code]
            self.persona = self.meta["persona"]
            base = cat
            where = f"the {code} P1 dials in references/claims.md"
        self.helpers = copy.deepcopy(base.get("helpers") or {})
        self.fields = copy.deepcopy(base["fields"])
        self.constraints = list(base["constraints"])
        self.assumptions = [f"Built from {where}, then the P{slot} settings."]
        self.label = dict(
            scenarios=[
                {
                    "id": self.meta["test"],
                    "role": "primary",
                    "expected": "present",
                    "strength": "clear",
                }
            ]
            + copy.deepcopy(self.meta["secondary"])
            + copy.deepcopy((cat.get("secondary") or []) if cell else []),
            opportunities=copy.deepcopy(base.get("opportunities") or self.meta["opps"]),
            interactions=copy.deepcopy(base.get("interactions") or self.meta["interactions"]),
            difficulty=1,
            traps=[],
            expected_verdict="accepted",
        )
        self.apply_defaults()

    # Global defaults from SKILL.md, for fields the claim leaves unset.
    def apply_defaults(self):
        f = self.fields
        married = f.get("filing_status") == {"fixed": "married"}
        defaults = {
            "planning_year": {"expr": "birth_year + 95"},
            "state": {"choice": list(NO_TAX_STATES)},
            "target_asset_mix": {"uniform_int": [3, 6]},
            "salary_inflation_adjusted": {"choice": [True, False], "weights": [0.7, 0.3]},
            "spouse_salary_share": {"fixed": 0},
            "backdoor_roth_available": {"choice": [True, False], "weights": [0.7, 0.3]},
            "annuity_ok": {"choice": [True, False], "weights": [0.8, 0.2]},
            "basis_balance": {"fixed": 0},
            "contribution_pre": {"fixed": 0},
            "contribution_roth": {"fixed": 0},
            "profit_share_percent": {"fixed": 0},
            "match_percent": {"fixed": 0},
            "contribution_hsa": {"fixed": 0},
            "contributions_taxable": {"fixed": 0},
            "balance_hsa": {"uniform": [0, 20000]},
            "balance_roth": {"uniform": [0, 100000]},
            "ss_age": {"uniform": [67.0, 70.0]},
            "inherited_ira_balance": {"fixed": 0},
            "original_owner_birth_year": {"fixed": None},
            "original_owner_deceased_year": {"fixed": None},
        }
        for k, v in defaults.items():
            f.setdefault(k, v)
        if "spouse_birth_year" not in f:
            self.set_spouse(married)

    def set_spouse(self, married, same_age=False):
        f, h = self.fields, self.helpers
        h.pop("_spouse_gap", None)
        if not married:
            f["spouse_birth_year"] = {"fixed": None}
            f["spouse_salary_share"] = {"fixed": 0}
        elif same_age:
            f["spouse_birth_year"] = {"expr": "birth_year"}
        else:
            h["_spouse_gap"] = {"uniform_int": [0, 4]}
            f["spouse_birth_year"] = {"expr": "birth_year + _spouse_gap"}

    def set(self, **kv):
        for k, v in kv.items():
            (self.helpers if k.startswith("_") else self.fields)[k] = v

    def replace_constraint(self, old, *new):
        if old not in self.constraints:
            raise KeyError(f"{self.code}-{self.slot}: constraint not found: {old}")
        i = self.constraints.index(old)
        self.constraints[i : i + 1] = list(new)

    def drop_constraint(self, old):
        self.replace_constraint(old)

    def scale_money(self, factor, include_salary=True):
        for k in MONEY_SCALE:
            if k == "salary" and not include_salary:
                continue
            leaf = self.fields.get(k)
            if isinstance(leaf, dict) and "uniform" in leaf:
                lo, hi = leaf["uniform"]
                leaf["uniform"] = [round(lo * factor, -3), round(hi * factor, -3)]
                if leaf["uniform"][0] == leaf["uniform"][1] == 0:
                    leaf["uniform"] = [0, 0]

    def to_single(self, factor=0.6, include_salary=True):
        self.fields["filing_status"] = {"fixed": "single"}
        self.set_spouse(False)
        self.scale_money(factor, include_salary)
        self.persona += " (flipped to single)"
        self.assumptions.append(f"P4: flipped to single; money ranges scaled by {factor}.")

    def to_married(self, share=None, same_age=False):
        self.fields["filing_status"] = {"fixed": "married"}
        self.set_spouse(True, same_age)
        if share is not None:
            self.fields["spouse_salary_share"] = share
        self.persona += " (flipped to married)"
        self.assumptions.append("P4: flipped to married.")

    def finish(self):
        # drop helpers nothing reads, including those only read by other dropped helpers
        def reads(leaf):
            out = set()
            if isinstance(leaf, dict):
                if "expr" in leaf:
                    out |= set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", leaf["expr"]))
                if "from" in leaf:
                    out.add(leaf["from"])
            return out

        names_used = {
            "_" + k for k, v in self.fields.items() if isinstance(v, dict) and v.get("missing")
        }
        for leaf in self.fields.values():
            names_used |= reads(leaf)
        for c in self.constraints:
            names_used |= set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", c))
        todo = [h for h in self.helpers if h in names_used]
        while todo:
            for name in reads(self.helpers[todo.pop()]):
                if name in self.helpers and name not in names_used:
                    names_used.add(name)
                    todo.append(name)
        for h in list(self.helpers):
            if h not in names_used:
                del self.helpers[h]
        perm = f"{self.code}-{self.slot}" + (f"-{self.cell}" if self.cell else "")
        params = {
            "permutation": perm,
            "claim": self.meta["test"],
            "persona": self.persona,
            "as_of": "2026-01",
            "record_version": "0.1.0",
            "helpers": self.helpers,
            "fields": {k: self.fields[k] for k in FIELDS},
            "constraints": self.constraints,
        }
        label = {"plan_id_pattern": f"{perm}-{{seed}}", "record_version": "0.1.0", **self.label}
        return params, label


# ---------------------------------------------------------------- slot settings


def p2(s: Spec):
    c = s.code
    if c == "IV":
        s.set(
            birth_year={"fixed": 1962},
            ss_age={"uniform": [66.0, 68.0]},
            ss_income={"uniform": [45000, 80000]},
        )
    elif c == "CU":
        s.helpers.pop("_gap_share", None)
        s.set(_gap={"uniform": [5000, 5600]})
    elif c == "BU":
        s.set(
            ss_income={"uniform": [30000, 35000]},
            expenses={"uniform": [68000, 76000]},
            balance_pre={"uniform": [550000, 750000]},
        )
        s.replace_constraint(
            "est_taxable_income(2027) - 50400 >= 14000",
            "est_taxable_income(2029) - 50400 >= 12000",
        )
        s.replace_constraint(
            "est_taxable_income(2027) - 50400 <= 26000",
            "est_taxable_income(2029) - 50400 <= 16000",
        )
        s.replace_constraint(
            "taxable_ss(2027) >= 0.85 * ss_income - 1", "taxable_ss(2029) >= 0.85 * ss_income - 1"
        )
    elif c == "TC":
        s.set(_room={"uniform": [5000, 5800]})
    elif c in ("CC",):
        s.persona = "pre_retiree"
        s.helpers.pop("_ret_age", None)
        s.set(
            birth_year={"uniform_int": [1965, 1966]},
            retirement_year={"uniform_int": [2030, 2031]},
            balance_pre={"uniform": [1000000, 2000000]},
            balance_taxable={"uniform": [200000, 500000]},
        )
    elif c == "SR":
        s.set(expenses={"uniform": [64000, 90000]}, balance_pre={"uniform": [900000, 1500000]})
        s.replace_constraint(
            "funded_ratio() >= 1.10", "funded_ratio() >= 0.85", "funded_ratio() <= 0.90"
        )
    elif c == "RM":
        s.set(balance_pre={"uniform": [2000000, 2800000]})
        s.replace_constraint(
            "rmd_year_magi() >= 230000", "rmd_year_magi() >= 215000", "rmd_year_magi() <= 225000"
        )
    elif c == "RP":
        s.set(salary={"uniform": [155000, 175000]})
        s.replace_constraint("magi_2026() >= 150000", "magi_2026() >= 143000")
        s.replace_constraint("magi_2026() <= 195000", "magi_2026() <= 148000")
    elif c == "IN":
        s.set(inherited_ira_balance={"uniform": [350000, 550000]})
    elif c == "EA":
        s.helpers.pop("_taxable_years", None)
        s.set(
            _short={"uniform": [0.5, 1.0]},
            balance_taxable={
                "expr": (
                    "(age_59_5_year() - first_retired_year() - _short)"
                    " * (expenses + health_expenses)"
                )
            },
        )
        s.replace_constraint(
            "penalty_free_years() <= age_59_5_year() - first_retired_year() - 1",
            "penalty_free_years() <= age_59_5_year() - first_retired_year() - 0.5",
        )
    elif c == "BR":
        s.set(_end={"uniform_int": [84, 86]}, planning_year={"expr": "birth_year + _end"})
    elif c == "GI":
        s.replace_constraint("funded_ratio() >= 0.78", "funded_ratio() >= 0.74")
        s.replace_constraint("funded_ratio() <= 0.88", "funded_ratio() <= 0.80")
    s.label["scenarios"][0]["strength"] = "marginal"
    s.label.update(difficulty=2, expected_verdict="marginal")


def p3(s: Spec):
    c = s.code
    if c == "IV":
        s.set(
            birth_year={"fixed": 1961},
            ss_age={"uniform": [66.0, 67.0]},
            ss_income={"uniform": [45000, 80000]},
        )
    elif c == "CU":
        s.helpers.pop("_gap_share", None)
        s.set(_gap={"uniform": [2000, 4000]})
    elif c == "BU":
        s.set(
            ss_income={"uniform": [24000, 28000]},
            expenses={"uniform": [52000, 58000]},
            balance_pre={"uniform": [500000, 700000]},
        )
        s.replace_constraint(
            "est_taxable_income(2027) - 50400 >= 14000",
            "est_taxable_income(2029) - 50400 >= -8000",
        )
        s.replace_constraint(
            "est_taxable_income(2027) - 50400 <= 26000",
            "est_taxable_income(2029) - 50400 <= -2000",
        )
        s.replace_constraint(
            "taxable_ss(2027) >= 0.85 * ss_income - 1", "taxable_ss(2029) >= 0.85 * ss_income - 1"
        )
        s.drop_constraint("pretax_exhausted_year() <= planning_year - 5")
    elif c == "TC":
        s.set(_room={"uniform": [2000, 4000]})
    elif c == "CC":
        s.persona = "pre_retiree"
        s.helpers.pop("_ret_age", None)
        s.set(
            birth_year={"uniform_int": [1962, 1964]},
            retirement_year={"uniform_int": [2027, 2029]},
            balance_pre={"uniform": [1000000, 2000000]},
            balance_taxable={"uniform": [200000, 500000]},
        )
    elif c == "SR":
        s.set(expenses={"uniform": [62000, 90000]}, balance_pre={"uniform": [1000000, 1700000]})
        s.replace_constraint(
            "funded_ratio() >= 1.10", "funded_ratio() >= 0.78", "funded_ratio() <= 0.84"
        )
    elif c == "RM":
        s.set(balance_pre={"uniform": [1600000, 2200000]})
        s.replace_constraint("rmd_year_magi() >= 230000", "rmd_year_magi() <= 200000")
    elif c == "RP":
        s.set(salary={"uniform": [140000, 170000]})
        s.replace_constraint("magi_2026() >= 150000", "magi_2026() >= 128000")
        s.replace_constraint("magi_2026() <= 195000", "magi_2026() <= 140000")
    elif c == "IN":
        s.set(_owner_gap={"uniform_int": [6, 10]})
        s.drop_constraint("owner_rmds_begun()")
    elif c == "EA":
        s.set(_ret_age={"uniform_int": [55, 57]})
    elif c == "BR":
        s.set(_end={"uniform_int": [77, 79]}, planning_year={"expr": "birth_year + _end"})
    elif c == "GI":
        s.set(
            ss_income={"uniform": [38000, 48000]},
            expenses={"uniform": [62000, 76000]},
            balance_pre={"uniform": [650000, 1200000]},
        )
        s.replace_constraint(
            "guaranteed_coverage() <= 0.45",
            "guaranteed_coverage() >= 0.55",
            "guaranteed_coverage() <= 0.65",
        )
        s.replace_constraint("funded_ratio() >= 0.78", "funded_ratio() >= 0.72")
        s.replace_constraint("funded_ratio() <= 0.88", "funded_ratio() <= 0.82")
    prim = s.label["scenarios"][0]
    prim["expected"] = "absent"
    prim.pop("strength", None)
    s.label.update(opportunities=[], difficulty=3, expected_verdict="accepted")
    s.label["interactions"] = [
        i for i in s.label["interactions"] if s.meta["test"] not in (i["a"], i["b"])
    ]


def p4(s: Spec):
    c = s.code
    if c == "IV":
        s.to_single(0.6)
        s.replace_constraint(
            "est_taxable_income(2026) <= 60800", "est_taxable_income(2026) <= 10400"
        )
    elif c == "CU":
        s.to_married(share={"fixed": 0.5}, same_age=True)
        s.persona = "pre_retiree (two earners of the same age)"
        s.set(
            contribution_pre={"expr": "household_deferral_limit(2026) - 2 * _gap"},
            contribution_roth={"fixed": 0},
            contributions_taxable={"expr": "2 * _gap * _cover"},
        )
        s.label["opportunities"][0]["size_per_year"] = [10000, 22500]
    elif c == "BU":
        s.to_married()
        s.set(
            expenses={"uniform": [150000, 165000]},
            health_expenses={"uniform": [12000, 15000]},
            ss_income={"uniform": [70000, 84000]},
            balance_pre={"uniform": [1200000, 1700000]},
            balance_roth={"uniform": [900000, 1500000]},
        )
        s.replace_constraint(
            "est_taxable_income(2027) - 50400 >= 14000",
            "est_taxable_income(2027) - 100800 >= 15000",
        )
        s.replace_constraint(
            "est_taxable_income(2027) - 50400 <= 26000",
            "est_taxable_income(2027) - 100800 <= 30000",
        )
        s.replace_constraint("est_magi(2027) <= 99000", "est_magi(2027) <= 208000")
    elif c == "TC":
        s.to_married(share={"fixed": 0.5})
        s.set(
            salary={"uniform": [170000, 280000]},
            contribution_pre={"expr": "household_deferral_limit(2026) - 2 * _room"},
            contributions_taxable={"expr": "2 * _room * _cover"},
        )
        s.replace_constraint("magi_2026() <= 133000", "magi_2026() <= 222000")
        s.scale_money(1.6, include_salary=False)
        s.label["opportunities"][0]["size_per_year"] = [12000, 28000]
    elif c == "CC":
        s.to_single(0.6)
        s.set(
            salary={"uniform": [100000, 146000]}, contributions_taxable={"uniform": [10000, 30000]}
        )
        s.drop_constraint("earner_salary(p2) >= 24500")
        s.replace_constraint("magi_2026() <= 222000", "magi_2026() <= 133000")
        s.replace_constraint(
            "est_magi(birth_year + 63) <= 208000",
            "abs(est_magi(birth_year + 63) - 109000) >= 10000",
        )
        s.replace_constraint(
            "abs(rmd_year_magi() - 218000) >= 10000", "abs(rmd_year_magi() - 109000) >= 10000"
        )
        s.label["opportunities"][0]["size_per_year"] = [24500, 24500]
    elif c == "SR":
        s.to_single(0.6)
    elif c == "RM":
        s.to_single(0.6)
        s.set(
            salary={"uniform": [120000, 190000]},
            expenses={"uniform": [60000, 90000]},
            balance_pre={"uniform": [1300000, 2200000]},
        )
        s.replace_constraint("rmd_year_magi() >= 230000", "rmd_year_magi() >= 120000")
        s.replace_constraint("magi_2026() <= 205000", "abs(magi_2026() - 109000) >= 10000")
        s.label["opportunities"][0]["size_per_year"] = [30000, 90000]
    elif c == "RP":
        s.to_married(share={"uniform": [0.3, 0.5]})
        s.set(
            salary={"uniform": [255000, 285000]},
            contribution_roth={"uniform": [10000, 24000]},
            contribution_pre={"expr": "household_deferral_limit(2026) - contribution_roth"},
        )
        s.replace_constraint("magi_2026() >= 150000", "magi_2026() >= 235000")
        s.replace_constraint("magi_2026() <= 195000", "magi_2026() <= 240000")
        s.label["opportunities"][0]["size_per_year"] = [15000, 15000]
    elif c == "IN":
        s.to_single(0.6)
        s.replace_constraint("magi_2026() <= 205000", "magi_2026() <= 130000")
        s.label["opportunities"][0]["size_per_year"] = [42000, 84000]
    elif c == "EA":
        s.to_single(0.6)
        s.label["opportunities"][0]["size_per_year"] = [24000, 66000]
    elif c == "BR":
        s.to_single(0.6)
        s.replace_constraint("implied_household_pia() >= 3500", "implied_household_pia() >= 1800")
        s.replace_constraint("implied_household_pia() <= 8000", "implied_household_pia() <= 4200")
    elif c == "GI":
        s.to_married()
        s.scale_money(1.6, include_salary=False)
        s.label["scenarios"][0]["strength"] = "marginal"
        s.label["expected_verdict"] = "marginal"
        s.label["opportunities"][0]["size_per_year"] = [10000, 40000]
    if c in ("IV", "SR", "BU"):
        for o in s.label["opportunities"]:
            if "size_per_year" in o and c != "BU":
                o["size_per_year"] = [round(v * 0.6, -3) for v in o["size_per_year"]]
    s.label["scenarios"][0]["note"] = "household flip; thresholds rescaled, confirm with checker"
    s.label.update(difficulty=2)


def p5(s: Spec):
    s.set(state={"choice": list(HIGH_TAX_STATES)})
    if s.cell:
        s.assumptions.append(
            "P5: high-tax state; state tax deepens the shortfall, so the claim stays present"
            " and the fix sizes do not change."
        )
        s.label["scenarios"][0]["note"] = "state flip; state tax deepens the shortfall"
        return
    s.assumptions.append(
        "P5: high-tax state; the claim stays present and state tax changes the opportunity's size."
    )
    s.label["scenarios"][0]["note"] = "state flip; size range changes"


def p6(s: Spec):
    if s.code == "GI":
        s.set(
            annuity_ok={"fixed": False},
            birth_year={"uniform_int": [1962, 1964]},
            retirement_year={"uniform_int": [2024, 2026]},
            ss_age={"uniform": [62.0, 64.0]},
            ss_income={"uniform": [18000, 28000]},
        )
        s.constraints += ["claim_year() >= 2026", "claim_year() > retirement_year"]
        s.label["scenarios"].append({"id": "ss_bridge", "role": "secondary", "expected": "present"})
        s.label["opportunities"] = [
            {
                "scenario": "income_floor_gap",
                "action": "delay_claim",
                "years": ["claim_year", "birth_year + 70"],
                "note": "annuities are ruled out, so delaying Social Security is the next-best fix",
            }
        ]
        s.label["traps"] = ["annuity_ok is false, so the obvious annuity fix is blocked"]
        s.label.update(difficulty=3)
        return
    assert s.code == "RP"
    s.set(
        backdoor_roth_available={"fixed": False},
        salary={"uniform": [165000, 190000]},
        contribution_roth={"uniform": [8000, 12000]},
    )
    s.replace_constraint("magi_2026() >= 150000", "magi_2026() >= 150000")
    s.replace_constraint(
        "magi_2026() <= 195000",
        "magi_2026() <= 160000",
        "magi_2026() - contribution_roth <= 152000",
    )
    s.label["opportunities"] = [
        {
            "scenario": "roth_phaseout",
            "action": "shift_roth_deferrals_to_pretax",
            "years": [2026, "retirement_year"],
            "size_per_year": [8000, 12000],
            "note": "then contribute to a Roth IRA directly",
        }
    ]
    s.label["traps"] = ["backdoor_roth_available is false, so the obvious backdoor fix is blocked"]
    s.label.update(difficulty=3)


def p7(s: Spec, comp: dict):
    block = comp[(s.code, s.cell)] if s.cell else comp[s.code]
    for k, v in (block.get("set") or {}).items():
        s.set(**{k: v})
    for c in block.get("drop_constraints") or []:
        s.drop_constraint(c)
    s.constraints += block.get("add_constraints") or []
    s.label.update(copy.deepcopy(block["label"]))
    s.label.update(difficulty=2, expected_verdict="accepted")
    src = block.get("_file", "composites.md")
    s.assumptions.append(f"P7: composite with {block['partner']} from references/{src}.")


def p8(s: Spec):
    field = (s.meta.get("p8_cell") or {}).get(s.cell) or s.meta["p8"]
    leaf = s.fields[field]
    s.helpers["_" + field] = leaf
    s.fields[field] = {"missing": True}
    pat = re.compile(rf"\b{field}\b")
    for k, v in list(s.fields.items()) + list(s.helpers.items()):
        if isinstance(v, dict) and "expr" in v and k != "_" + field:
            v["expr"] = pat.sub("_" + field, v["expr"])
        if isinstance(v, dict) and v.get("from") == field:
            v["from"] = "_" + field
    s.constraints = [pat.sub("_" + field, c) for c in s.constraints]
    s.assumptions.append(
        f"P8: {field} is missing; its P1 range is drawn as the helper _{field}"
        " so the hidden household keeps the claim."
    )
    s.label.update(opportunities=[], difficulty=3, expected_verdict="needs_data")


def apply_cell_slot(s: Spec, block: dict):
    """P2 or P3 for a shortfall-driver cell: the catalog gives the dials that move."""
    for k, v in (block.get("set") or {}).items():
        s.set(**{k: copy.deepcopy(v)})
    if "constraints" in block:
        s.constraints = list(block["constraints"])
    prim = s.label["scenarios"][0]
    if s.slot == 2:
        prim["strength"] = "marginal"
        if block.get("outcome_marginal", True):
            for sc in s.label["scenarios"]:
                if sc["id"] == "median_shortfall":
                    sc["strength"] = "marginal"
        if "opportunities" in block:
            s.label["opportunities"] = copy.deepcopy(block["opportunities"])
        s.label.update(difficulty=2, expected_verdict="marginal")
    else:
        prim["expected"] = "absent"
        prim.pop("strength", None)
        s.label["scenarios"] = [prim] + copy.deepcopy(block.get("secondary") or [])
        s.label.update(opportunities=[], interactions=[], difficulty=3, expected_verdict="accepted")
    if block.get("note"):
        s.assumptions.append(f"P{s.slot}: {block['note']}")


def build_cell(code, slot, cell, cat, comp):
    block = cat[(code, cell)]
    s = Spec(code, slot, block, cell)
    if slot in (2, 3):
        apply_cell_slot(s, block[f"p{slot}"])
    elif slot == 5:
        p5(s)
    elif slot == 7:
        p7(s, comp)
    elif slot == 8:
        p8(s)
    return s


def build(code, slot, cat, comp, cell=None):
    if cell:
        return build_cell(code, slot, cell, cat, comp)
    s = Spec(code, slot, cat[code])
    if slot == 2:
        p2(s)
    elif slot == 3:
        p3(s)
    elif slot == 4:
        p4(s)
    elif slot == 5:
        p5(s)
    elif slot == 6:
        p6(s)
    elif slot == 7:
        p7(s, comp)
    elif slot == 8:
        p8(s)
    return s


def plan(cat, comp):
    for code in CLAIMS:
        for slot in range(1, 9):
            if (slot == 6 and code not in ("RP", "GI")) or (slot == 7 and code == "BU"):
                continue
            yield code, slot, None
    for d in DEFINED:
        for cell in d.cells:
            if (d.code, cell) not in cat:
                continue
            for slot in (1, 2, 3):
                yield d.code, slot, cell
            if cell == d.slots.P5:
                yield d.code, 5, cell
            if any(c.cell == cell for c in d.composites) and (d.code, cell) in comp:
                yield d.code, 7, cell
            yield d.code, 8, cell


def unbuilt(cat, comp) -> list[str]:
    """Definition cells and composites with no catalog block, which plan() skips."""
    out = []
    for d in DEFINED:
        out += [f"{d.code} {cell}" for cell in d.cells if (d.code, cell) not in cat]
        out += [f"{d.code} P7 {c.cell}" for c in d.composites if (d.code, c.cell) not in comp]
    return out


class Dumper(yaml.SafeDumper):
    pass


def _flow_dict(dumper, data):
    # one range leaf per line, as the skill writes them
    flow = all(not isinstance(v, (dict,)) for v in data.values()) and len(data) <= 4
    return dumper.represent_mapping("tag:yaml.org,2002:map", data, flow_style=flow)


def _flow_list(dumper, data):
    flow = all(
        not isinstance(v, (dict, list)) and not (isinstance(v, str) and " " in v) for v in data
    )
    return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=flow)


Dumper.add_representer(dict, _flow_dict)
Dumper.add_representer(list, _flow_list)


def dump(obj):
    return yaml.dump(obj, Dumper=Dumper, sort_keys=False, width=200, allow_unicode=True)


def load_ride_alongs(path: Path) -> dict:
    """Side claims the light checker saw fire in 70%+ of a spec's draws."""
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text()) or {}


def add_ride_alongs(label: dict, extra: list) -> None:
    have = {s["id"] for s in label["scenarios"]}
    for item in extra:
        if item["id"] not in have:
            label["scenarios"].append(
                {
                    "id": item["id"],
                    "role": "secondary",
                    "expected": "present",
                    "note": (
                        f"confirm with checker; fired in {item['rate']:.0%} of light-checker draws"
                    ),
                }
            )


def _code_of(permutation: str) -> str:
    return permutation.split("-")[0]


def _write_manifest(path: Path, rows: list[dict], only: str | None) -> None:
    """The manifest: every row when ``only`` is None; else the old file with only that code's
    rows replaced (in place, or after the codes that come before it in build order)."""
    if only is None or not path.exists():
        old, fields = [], list(rows[0])
    else:
        with open(path, newline="") as fh:
            reader = csv.DictReader(fh)
            old, fields = list(reader), list(reader.fieldnames or rows[0])
        order = list(CLAIMS) + [d.code for d in DEFINED]

        def rank(code):
            return order.index(code) if code in order else len(order)

        first = next((i for i, r in enumerate(old) if _code_of(r["permutation"]) == only), None)
        old = [r for r in old if _code_of(r["permutation"]) != only]
        if first is None:
            first = max(
                (i + 1 for i, r in enumerate(old) if rank(_code_of(r["permutation"])) < rank(only)),
                default=0,
            )
        rows = old[:first] + rows + old[first:]
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def build_specs(only=None, skill=None, out=None, echo=print) -> dict:
    """Build and validate specs, as main() does; the entry point for callers in Python.

    ``only`` is a code (a claims.md claim, or a defined scenario): only its specs are built and
    only its rows of manifest.csv change. ``skill`` and ``out`` default to the skill folder and
    ``ranges/specs``; the manifest goes next to ``out``. The scenario definitions are read
    afresh on every call. ``echo`` gets each line main() prints. Returns ``{"rows": manifest
    rows of the specs built, "failures": count, "skipped": definition cells and composites with
    no catalog block, "output": {permutation: check_output.py stdout} for each spec that failed
    or warned}``. Raises ValueError for an unknown ``only``."""
    global DEFINITIONS, DEFINED, SHORTFALL
    DEFINITIONS, DEFINED, SHORTFALL = load_definitions()
    here = Path(__file__).resolve().parent
    skill = Path(skill or here.parent / "skills" / "retirement-scenario-synth")
    out = Path(out or here / "specs")
    if only is not None and only not in CLAIMS and only not in DEFINITIONS:
        known = ", ".join(list(CLAIMS) + [d.code for d in DEFINED])
        raise ValueError(f"--only {only}: not a claim code or a defined scenario ({known})")
    out.mkdir(parents=True, exist_ok=True)
    cat, comp = load_catalog(skill)
    missing = [m for m in unbuilt(cat, comp) if only is None or m.split()[0] == only]
    if missing:
        echo("no catalog block, skipped: " + ", ".join(missing))
    ride = load_ride_alongs(here / "ride_alongs.yaml")
    check = skill / "scripts" / "check_output.py"
    scenarios = str(scenario_definition.SCENARIO_DIR)
    rows, failures, output = [], 0, {}
    for code, slot, cell in plan(cat, comp):
        if only is not None and code != only:
            continue
        s = build(code, slot, cat, comp, cell)
        params, label = s.finish()
        perm = params["permutation"]
        add_ride_alongs(label, ride.get(perm, []))
        md = (
            "```yaml\n"
            + dump(s.assumptions)
            + "```\n\n```yaml\n"
            + dump(params)
            + "```\n\n```yaml\n"
            + dump(label)
            + "```\n"
        )
        (out / f"{perm}.md").write_text(md)
        (out / f"{perm}_record_params.yaml").write_text(dump(params))
        (out / f"{perm}_label.yaml").write_text(dump(label))
        # the validator reads the same definitions folder as the builder (for the codes its
        # CLAIMS does not hard-code), whatever $SCENARIO_KIT_SCENARIOS or --skill says
        r = subprocess.run(
            [sys.executable, "-B", str(check), str(out / f"{perm}.md"), "--scenarios", scenarios],
            capture_output=True,
            text=True,
        )
        ok = r.returncode == 0
        failures += not ok
        warns = [line for line in r.stdout.splitlines() if line.startswith("WARN")]
        if not ok or warns:
            echo(f"{perm}: {'FAIL' if not ok else 'warn'}\n" + r.stdout)
            output[perm] = r.stdout
        prim = [x["id"] for x in label["scenarios"] if x["role"] == "primary"]
        rows.append(
            dict(
                permutation=perm,
                claim=params["claim"],
                slot=f"P{slot}",
                persona=params["persona"],
                primary=" + ".join(prim),
                expected="absent" if slot == 3 else "present",
                expected_verdict=label["expected_verdict"],
                difficulty=label["difficulty"],
                constraints=len(params["constraints"]),
                validator="pass" if ok else "fail",
            )
        )
    if rows:
        _write_manifest(out.parent / "manifest.csv", rows, only)
    echo(f"{len(rows)} specs written, {failures} failed validation")
    return {"rows": rows, "failures": failures, "skipped": missing, "output": output}


def main(argv=None):
    ap = argparse.ArgumentParser()
    here = Path(__file__).resolve().parent
    ap.add_argument("--skill", default=str(here.parent / "skills" / "retirement-scenario-synth"))
    ap.add_argument("--out", default=str(here / "specs"))
    ap.add_argument(
        "--only",
        metavar="CODE",
        help="build one code's specs (IV, LB, ...) and update only its manifest rows",
    )
    args = ap.parse_args(argv)
    try:
        result = build_specs(args.only, Path(args.skill), Path(args.out))
    except ValueError as e:
        ap.error(str(e))
    return 1 if result["failures"] else 0


if __name__ == "__main__":
    sys.exit(main())
