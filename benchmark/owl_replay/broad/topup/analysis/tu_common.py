"""Shared constants and helpers for the top-up analysis (V0, V6, V7). Reads topup/analysis/data/ only
(written by extract.py from raw/). Same conventions as broad/analysis/common.py: faster_healthcare_costs is
left out of every aggregate (it gives the same results as stress_healthcare), so 10 scenarios count."""

import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
TOPUP = os.path.dirname(HERE)
BROAD = os.path.dirname(TOPUP)
RAW = os.path.join(BROAD, "raw")
DATA = os.environ.get("TOPUP_ANALYSIS_DATA", os.path.join(HERE, "data"))  # override only for a dev test
TABLES = os.environ.get("TOPUP_ANALYSIS_TABLES", os.path.join(HERE, "tables"))
os.makedirs(TABLES, exist_ok=True)
os.makedirs(DATA, exist_ok=True)

VARS = ("V0", "V6", "V7")
VAR_LABEL = {"V0": "V0 (taxable, pre-tax, HSA, Roth)", "V6": "V6 (taxable, HSA, Roth, pre-tax)",
             "V7": "V7 (taxable, pre-tax within the cap, HSA, Roth, pre-tax above the cap)"}
GROUPS = ["BU-1", "BU-2", "BU-3", "BU-5", "IV-4", "vcases"]
SCEN = ["base", "stress_early", "stress_inflation", "stress_healthcare", "lower_returns", "higher_inflation",
        "higher_volatility", "resampled_history", "social_security_cut", "tax_cuts_expire_early"]
SCEN11 = SCEN + ["faster_healthcare_costs"]
SCEN_SHORT = {"base": "base", "stress_early": "early", "stress_inflation": "infl+2", "stress_healthcare": "health",
              "lower_returns": "lowret", "higher_inflation": "hiinfl", "higher_volatility": "hivol",
              "resampled_history": "history", "social_security_cut": "SS cut", "tax_cuts_expire_early": "tax",
              "faster_healthcare_costs": "fasthc"}
STRESS_SCEN = ("stress_early", "stress_inflation", "stress_healthcare")
PLANS = ["optimized", "base"]
BANKS = ("mc100", "s1001x1000")
ACCT = ("taxable", "pretax", "roth", "hsa")
FIGS = ("probability_of_success", "sustainable_spending", "median_net_to_heirs", "shortfall_severity",
        "healthcare_risk", "early_retirement_risk", "inflation_risk")
FIG_SHORT = {"probability_of_success": "success", "sustainable_spending": "p10 spend",
             "median_net_to_heirs": "median heirs", "shortfall_severity": "shortfall sev.",
             "healthcare_risk": "health risk", "early_retirement_risk": "early risk", "inflation_risk": "infl. risk"}
BANDS = (0.001, 0.002, 0.0031, 0.0064)  # tie bands (share of the need), as the broad run
TIE = 0.001
KEY = ["case", "plan", "scenario", "path"]
# per-path events stored in the cells (rules.PP_EVENTS)
PP_EVENTS = ("income_cap_binding", "income_cap_conv_cut", "cap_cut_then_topup_pretax", "rmd_floor", "rmd_over_cap",
             "xmax", "topup_any", "topup_pretax", "topup_hsa", "topup_roth", "hsa_cap_shares", "hsa_cap_topup",
             "deposit", "plan_edge_pretax", "plan_edge_hsa", "share_on_empty_pretax",
             "topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left", "topup_raised_income_over_cap")
NEW_EVENTS = ("topup_pretax_in_room", "topup_pretax_over_cap", "roth_while_pretax_left",
              "topup_raised_income_over_cap")


def load(name, **kw):
    return pd.read_parquet(os.path.join(DATA, name + ".parquet"), **kw)


def save(df, name, index=False):
    path = os.path.join(TABLES, name + ".csv")
    df.to_csv(path, index=index)
    return path


def md(df, floatfmt=None, index=False, default="{:.2f}"):
    """A plain markdown table."""
    d = df.reset_index() if index else df
    cols = [str(c) for c in d.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in d.iterrows():
        vals = []
        for c in d.columns:
            v = r[c]
            if isinstance(v, (float, np.floating)):
                if np.isnan(v):
                    vals.append("-")
                elif floatfmt and c in floatfmt:
                    vals.append(floatfmt[c].format(v))
                else:
                    vals.append(default.format(v))
            else:
                vals.append(str(v))
        out.append("| " + " | ".join(vals) + " |")
    return "\n".join(out)


def write_md(name, text):
    path = os.path.join(TABLES, name + ".md")
    with open(path, "w") as f:
        f.write(text.rstrip() + "\n")
    return path


def scen_sort(df, col="scenario", short=True):
    d = df.copy()
    d[col] = pd.Categorical(d[col], SCEN11, ordered=True)
    d = d.sort_values([c for c in ("variant", "plan") if c in d.columns] + [col])
    d[col] = d[col].astype(str)
    if short:
        d[col] = d[col].map(SCEN_SHORT)
    return d


def group_sort(df, col="group"):
    d = df.copy()
    d[col] = pd.Categorical(d[col], GROUPS + ["all"], ordered=True)
    d = d.sort_values([c for c in ("variant", "plan") if c in d.columns] + [col])
    d[col] = d[col].astype(str)
    return d


def case_meta():
    """case -> group, target (the need, real), horizon (plan years), age0, from the V0 mc100 cells."""
    c = load("cells", columns=["case", "group", "variant", "bank", "status", "target", "horizon", "age0"])
    c = c[(c.status == "ok") & (c.variant == "V0") & (c.bank == "mc100")]
    return c.drop_duplicates("case")[["case", "group", "target", "horizon", "age0"]].reset_index(drop=True)


def paths_wide(cols, scen=SCEN, owl=True):
    """mc100 per-path columns of V0, V6 and V7 side by side (<variant>_<col>), with Owl F03 on the same path
    (owl_success, owl_spending, owl_heirs) and the case's group, target, horizon and age0."""
    p = load("paths_mc100", columns=[*KEY, "variant", *cols])
    p = p[p.scenario.isin(scen)]
    w = p.pivot(index=KEY, columns="variant", values=list(cols))
    w.columns = [f"{v}_{c}" for c, v in w.columns]
    w = w.reset_index()
    if owl:
        t = load("truth_paths")
        w = w.merge(t, on=KEY, how="left", validate="1:1")
    return w.merge(case_meta(), on="case", how="left", validate="m:1")


def classify(df, spend_col, success_col, band=TIE):
    """Class of each failing path against Owl, as the broad run (analysis/b_why.py, tie band sensitivity):
    market = Owl spending < need x (1 - band); rule = rule spending < need x (1 - band) and Owl spending >
    need x (1 + band); tie = any other failing path; '' for a funded path."""
    owl_m = df.owl_spending / df.target - 1
    rule_m = 1 - df[spend_col] / df.target
    fail = df[success_col] == 0
    mk = owl_m < -band
    rl = (owl_m > band) & (rule_m > band)
    return np.where(~fail, "", np.where(mk, "market", np.where(rl, "rule", "tie")))
