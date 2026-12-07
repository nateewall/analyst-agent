"""Shared loading and table helpers for the broad-run analysis (reads analysis/data/ only)."""

import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TABLES = os.path.join(HERE, "tables")
os.makedirs(TABLES, exist_ok=True)

GROUPS = ["BU-1", "BU-2", "BU-3", "BU-5", "IV-4", "vcases"]
# faster_healthcare_costs is the same test as stress_healthcare (raw/checks/healthcare_scenarios_identical.json):
# it is left out of every aggregate, so each distinct scenario counts once.
SCEN = ["base", "stress_early", "stress_inflation", "stress_healthcare", "lower_returns", "higher_inflation",
        "higher_volatility", "resampled_history", "social_security_cut", "tax_cuts_expire_early"]
SCEN_SHORT = {"base": "base", "stress_early": "early", "stress_inflation": "infl+2", "stress_healthcare": "health",
              "lower_returns": "lowret", "higher_inflation": "hiinfl", "higher_volatility": "hivol",
              "resampled_history": "history", "social_security_cut": "SS cut", "tax_cuts_expire_early": "tax"}
STRESS_SCEN = ("stress_early", "stress_inflation", "stress_healthcare")
PLANS = ["optimized", "base"]
ACCT = ("taxable", "pretax", "roth", "hsa")
FIGS = ("probability_of_success", "sustainable_spending", "median_net_to_heirs", "shortfall_severity",
        "healthcare_risk", "early_retirement_risk", "inflation_risk")
FIG_SHORT = {"probability_of_success": "success", "sustainable_spending": "p10 spend",
             "median_net_to_heirs": "median heirs", "shortfall_severity": "shortfall sev.",
             "healthcare_risk": "health risk", "early_retirement_risk": "early risk", "inflation_risk": "infl. risk"}
TIE = 1e-3  # 0.1% of the need


def load(name, **kw):
    return pd.read_parquet(os.path.join(DATA, name + ".parquet"), **kw)


def cells():
    c = load("cells")
    return c


def group_of():
    c = load("cells", columns=["case", "group"]).drop_duplicates()
    return dict(zip(c["case"], c["group"], strict=True))


def save(df, name, index=False):
    path = os.path.join(TABLES, name + ".csv")
    df.to_csv(path, index=index)
    return path


def md(df, floatfmt=None, index=False):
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
                    vals.append(f"{v:.2f}")
            else:
                vals.append(str(v))
        out.append("| " + " | ".join(vals) + " |")
    return "\n".join(out)


def write_md(name, text):
    path = os.path.join(TABLES, name + ".md")
    with open(path, "w") as f:
        f.write(text.rstrip() + "\n")
    return path


def pct(x, d=1):
    return f"{100 * x:.{d}f}%"
