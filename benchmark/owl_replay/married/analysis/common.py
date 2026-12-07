"""Shared constants and helpers for the married pilot analysis (IV-1 r0-r7 and its arms, the 8 single versions,
and the single side grid on the 52 broad single cases).

Reads analysis/data/ only (written by extract.py from married/raw/ and, read only, broad/raw/truth/ for the
single side grid's stored Owl truth). Same conventions as broad/analysis/common.py and
broad/topup/analysis/tu_common.py: faster_healthcare_costs is left out of every aggregate (it gives the same
results as stress_healthcare), so 10 scenarios count; classes against Owl F03 at the bands 0.1%, 0.2%, 0.31%,
0.64% of the need, plus the married band b_m (design D.2), which b_fail.py computes and writes to
tables/B_bm.json.
"""

import json
import math
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
MARRIED = os.path.dirname(HERE)
SCOPE = os.path.dirname(MARRIED)
RAW = os.path.join(MARRIED, "raw")
BROAD = os.path.join(SCOPE, "broad")  # read only
BROAD_RAW = os.path.join(BROAD, "raw")
# (full married grid) MARRIED_ANALYSIS_SCOPE=full pools the pilot's IV-1 cells with the full grid's records (raw/index.json,
# set names full_* pooled with the pilot's: see extract.POOL); data in data_full/, tables in tables_full/. Unset, every
# script keeps its pilot meaning (raw/index_pilot.json, data/, tables/), so a pilot rebuild gives the pilot's tables.
SCOPE_MODE = os.environ.get("MARRIED_ANALYSIS_SCOPE", "pilot")
assert SCOPE_MODE in ("pilot", "full"), SCOPE_MODE
FULL = SCOPE_MODE == "full"
DATA = os.environ.get("MARRIED_ANALYSIS_DATA", os.path.join(HERE, "data_full" if FULL else "data"))
TABLES = os.environ.get("MARRIED_ANALYSIS_TABLES", os.path.join(HERE, "tables_full" if FULL else "tables"))
os.makedirs(DATA, exist_ok=True)
os.makedirs(TABLES, exist_ok=True)


def _manifest_cases():
    with open(os.path.join(MARRIED, "cases", "manifest.json")) as f:
        return json.load(f)["cases"]


def spec_of(case):
    """The spec of a married case id ('BU-4_r3@S2' -> 'BU-4'); a single broad case's id up to its draw."""
    return case.split("@")[0].rsplit("_r", 1)[0]


SPEC_ORDER = ("IV-1", "BU-4", "IV-2", "IV-3", "IV-5", "IV-7", "BR-7", "SR-2", "SR-3", "SR-1", "SR-5", "SR-7")


def _rec_key(r):
    s = spec_of(r)
    return (SPEC_ORDER.index(s) if s in SPEC_ORDER else 99, s, int(r.rsplit("_r", 1)[1]))


def arm_cases(arm, status="ok"):
    """(full grid) Married-manifest case ids of one arm (M1, single, S2, S2-60, S1, xmax167) with the status, pilot
    entries only in pilot mode, pilot and full entries in full mode; ordered by spec and draw."""
    out = [e["id"] for e in _manifest_cases() if e["arm"] == arm and (status is None or e["status"] == status)
           and (FULL or e.get("grid_step", "pilot") == "pilot")]
    return sorted(out, key=lambda c: _rec_key(c.split("@")[0]))


if FULL:
    RECORDS = tuple(arm_cases("M1"))
else:
    RECORDS = tuple(f"IV-1_r{k}" for k in range(8))
SCEN = ["base", "stress_early", "stress_inflation", "stress_healthcare", "lower_returns", "higher_inflation",
        "higher_volatility", "resampled_history", "social_security_cut", "tax_cuts_expire_early"]
SCEN11 = SCEN + ["faster_healthcare_costs"]
SCEN_SHORT = {"base": "base", "stress_early": "early", "stress_inflation": "infl+2", "stress_healthcare": "health",
              "lower_returns": "lowret", "higher_inflation": "hiinfl", "higher_volatility": "hivol",
              "resampled_history": "history", "social_security_cut": "SS cut", "tax_cuts_expire_early": "tax",
              "faster_healthcare_costs": "fasthc"}
PLANS = ["optimized", "base"]
BANDS = (0.001, 0.002, 0.0031, 0.0064)
TIE = 0.001
ACCT = ("taxable", "pretax", "roth", "hsa")
KEY = ["case", "plan", "scenario", "path"]
SINGLE_GROUPS = ["BU-1", "BU-2", "BU-3", "BU-5", "IV-4", "vcases"]
VARIANTS_ALL = ("V0", "V1", "V2", "V3", "V4", "V5", "V6", "V7", "VM1", "VM4", "VM5", "VS1")
VAR_LABEL = {
    "V0": "V0 shares with guardrails (taxable, pre-tax, HSA, Roth)",
    "V1": "V1 no income cap", "V2": "V2 Roth before HSA", "V3": "V3 no HSA cap", "V4": "V4 no conversions",
    "V5": "V5 fixed real dollars, no cap", "V6": "V6 pre-tax last", "V7": "V7 cap-aware top-up",
    "VM1": "VM1 income cap at the bracket top", "VM4": "VM4 IRMAA guard", "VM5": "VM5 cap-aware, Roth last",
    "VS1": "VS1 bracket-top cap in the 3 years before the first death",
}


def load(name, **kw):
    """A data table. Small integer columns (int8/int16 in the parquet files) are widened to int64: pandas casts a
    groupby lambda's result back to the column's dtype, and arithmetic on an int8 count then overflows."""
    df = pd.read_parquet(os.path.join(DATA, name + ".parquet"), **kw)
    small = [c for c, t in df.dtypes.items() if str(t) in ("int8", "int16", "int32", "uint8", "uint16")]
    if small:
        df[small] = df[small].astype(np.int64)
    return df


def save(df, name, index=False):
    path = os.path.join(TABLES, name + ".csv")
    df.to_csv(path, index=index)
    return path


def save_json(obj, name):
    path = os.path.join(TABLES, name + ".json")
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=_jsonable)
    return path


def load_json(name):
    with open(os.path.join(TABLES, name + ".json")) as f:
        return json.load(f)


def _jsonable(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return None if np.isnan(x) else float(x)
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, (np.bool_,)):
        return bool(x)
    raise TypeError(type(x))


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
    if FULL:  # (full grid) the sections shared with the pilot write tables/ in their text: point it at tables_full/
        import re
        text = re.sub(r"(?<![\w/])tables/", "tables_full/", text)
    path = os.path.join(TABLES, name + ".md")
    with open(path, "w") as f:
        f.write(text.rstrip() + "\n")
    return path


def bname(b):
    return f"{100 * b:g}%"


def classify(df, spend_col, success_col, band=TIE, owl_col="owl_spending", target_col="target"):
    """Class of each failing path against Owl (as broad/analysis/b_why.py and the top-up analysis):
    market = Owl spending < need x (1 - band); rule = rule spending < need x (1 - band) and Owl spending >
    need x (1 + band); tie = any other failing path; '' for a funded path."""
    owl_m = df[owl_col] / df[target_col] - 1
    rule_m = 1 - df[spend_col] / df[target_col]
    fail = df[success_col] == 0
    mk = owl_m < -band
    rl = (owl_m > band) & (rule_m > band)
    return np.where(~fail, "", np.where(mk, "market", np.where(rl, "rule", "tie")))


def rule_fail(df, spend_col, success_col, band, owl_col="owl_spending", target_col="target"):
    """Boolean: a rule failure at the band (the rule fails by more than the band, Owl funds by more than it)."""
    owl_m = df[owl_col] / df[target_col] - 1
    rule_m = 1 - df[spend_col] / df[target_col]
    return ((df[success_col] == 0) & (owl_m > band) & (rule_m > band)).to_numpy()


def rule_funds_owl_fails(df, success_col, band, owl_col="owl_spending", target_col="target"):
    owl_m = df[owl_col] / df[target_col] - 1
    return ((df[success_col] == 1) & (owl_m < -band)).to_numpy()


def binom_two_sided(r, k):
    """Exact two-sided binomial test of r against k (H0: p = 0.5 on the r + k discordant paths)."""
    n = r + k
    if n == 0:
        return 1.0
    from scipy.stats import binomtest
    return float(binomtest(int(r), int(n), 0.5, alternative="two-sided").pvalue)


def cluster_boot(df, cluster, cols, stat, n_boot=10000, seed=20261207):
    """Record-cluster bootstrap: df has one row per cluster with the summed columns `cols`; stat(sums) gives
    the statistic from column sums. Returns (estimate, lo, hi) of the 95% percentile interval."""
    d = df.set_index(cluster)[list(cols)].astype(float)
    est = stat(d.sum())
    if len(d) < 2:
        return est, np.nan, np.nan
    rng = np.random.default_rng(seed)
    X = d.to_numpy()
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    S = X[idx].sum(axis=1)  # (n_boot, ncols)
    vals = np.array([stat(pd.Series(S[b], index=d.columns)) for b in range(n_boot)])
    vals = vals[np.isfinite(vals)]
    return est, float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def cluster_boot_fast(num, den, n_boot=10000, seed=20261207):
    """Ratio bootstrap over clusters, vectorised: num (C, K) and den (C,) per cluster; returns, per column of num,
    (estimate, lo, hi) of 100 x sum(num) / sum(den)."""
    num = np.atleast_2d(np.asarray(num, float))
    if num.shape[0] != len(den):
        num = num.T
    den = np.asarray(den, float)
    est = 100 * num.sum(0) / den.sum()
    if len(den) < 2:
        return [(e, np.nan, np.nan) for e in est]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(den), size=(n_boot, len(den)))
    S = num[idx].sum(axis=1) / den[idx].sum(axis=1)[:, None] * 100
    lo, hi = np.percentile(S, 2.5, axis=0), np.percentile(S, 97.5, axis=0)
    return [(float(e), float(a), float(b)) for e, a, b in zip(est, lo, hi, strict=True)]


def scen_sort(df, col="scenario", short=True):
    d = df.copy()
    d[col] = pd.Categorical(d[col], SCEN11, ordered=True)
    d = d.sort_values([c for c in ("variant", "plan") if c in d.columns] + [col])
    d[col] = d[col].astype(str)
    if short:
        d[col] = d[col].map(SCEN_SHORT)
    return d


def fmt_ci(e, lo, hi, d=2):
    if lo is None or (isinstance(lo, float) and math.isnan(lo)):
        return f"{e:+.{d}f}"
    return f"{e:+.{d}f} [{lo:+.{d}f}, {hi:+.{d}f}]"


def bm():
    """The married band b_m (share of the need), from tables/B_bm.json (written by b_fail.py)."""
    return float(load_json("B_bm")["b_m"])


def bands_with_bm():
    b = bm()
    out = list(BANDS)
    if all(abs(b - x) > 1e-12 for x in out):
        out.append(b)
    return tuple(sorted(out))


# ------------------------------------------------------------------ per-path frames


def cell_meta():
    """(case, plan) -> set-independent facts of the case from its ok replay cells: target, horizon, age0, n_d,
    survivor_years, arm, record, group."""
    c = load("cells", columns=["case", "plan", "status", "target", "horizon", "age0", "n_d", "survivor_years", "arm",
                               "record", "group", "birth_year"])
    c = c[c.status == "ok"].drop(columns="status").drop_duplicates(["case", "plan"])
    return c.reset_index(drop=True)


def truth(cfg="F03"):
    t = load("truth_paths")
    t = t[t.cfg == cfg].drop(columns="cfg")
    return t


def paths_wide(cases, variants, cols, scen=SCEN, bank="mc100", owl=True, plans=PLANS):
    """Per-path columns of the given variants side by side (<variant>_<col>) on the cases' cells of one bank,
    with Owl F03 on the same path (owl_success, owl_spending, owl_heirs) and the case's facts. A variant that has
    no cell for a (case, plan, scenario) leaves NaN there (e.g. VM4 on the base plan)."""
    name = "paths_mc100" if bank == "mc100" else "paths_1000"
    p = load(name, columns=[*KEY, "variant", *cols])
    p = p[p.case.isin(set(cases)) & p.variant.isin(set(variants)) & p.scenario.isin(set(scen))
          & p.plan.isin(set(plans))]
    w = p.pivot(index=KEY, columns="variant", values=list(cols))
    w.columns = [f"{v}_{c}" for c, v in w.columns]
    w = w.reset_index()
    if owl and bank == "mc100":
        w = w.merge(truth("F03"), on=KEY, how="left", validate="1:1")
    return w.merge(cell_meta(), on=["case", "plan"], how="left", validate="m:1")
