"""The build's checks in one short file: checks/out/build_checks.json.

Reads each check's JSON under checks/out (step 1: E2, E4, E10; step 2: E1a, E1b, E3, E5, E6, E7, E11; audit
round 1: the setup stamp, the probe runs of E2, E3, E4, E7 and E11, and the reported items: the VM4 miss rate,
the mapping offsets, the setup facts and the audit verdicts), and re-verifies two hard rules: the broad sources the married copy was taken from are unchanged (md5 against
checks/out/copy_md5.json), and the two git working trees are clean (git status --porcelain, read only).
usage: python build_checks.py
"""

import hashlib
import json
import os
import subprocess

import mcommon as mc

REPOS = ("/home/user/analyst-agent", f"{mc.S}/integrate")


def load(name):
    p = os.path.join(mc.OUT, name)
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def verdict(d):
    if d is None:
        return None
    return bool(d["ok"]) if "ok" in d else bool(d.get("pass"))


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def main():
    rows = {}
    spec = [
        ("E1a", "e1a_params.json", "params_from_plan and rule_params of the married copy equal the broad module's on "
                                   "all 52 single cases x 2 plans; fresh solves equal the cached setups"),
        ("E1b", "e1b_regression.json", "1,924 side_e1 replay cells through the married copy equal the stored broad "
                                       "cells exactly (only allowed keys added)"),
        ("E2", "e2_converter.json", "converter on the 96 draws, refusals, solved plans"),
        ("E3", "e3_meanpath.json", "mean path on 96 pilot plans: replay at Owl's own loop values meets every bar; "
                                   "plain-run misses start at Owl loop-residual years"),
        ("E4", "e4_data.json", "data checks: Params against Owl, Medicare at Owl's MAGI and on the mean path, "
                               "survivor arms, state income tax at Owl's flows (no state tax in the pilot's states); "
                               "survivor SS against the record's split reported"),
        ("E5", "e5_units.json", "unit tests for Tier 1, the variants and the counters"),
        ("E6", "e6_identity.json", "counters on/off and flags-off identity on 20 single + 20 married cells"),
        ("E7", "e7_owl_pinned.json", "Owl pinned to V0's mean-path decisions lands at the need (exact tax families)"),
        ("E10", "e10_truth.json", "Owl F03 funds every plan on its mean path; truth decisions per person (p2 "
                                  "exactly 0 under M1 and xmax167, the deceased 0 from n_d)"),
        ("E11", "e11_retainer.json", "Roth floor equals Owl's roth_maturation right-hand side; no breach on the mean "
                                     "path"),
        ("stamp", "stamp_setups.json", "audit round 1: every cached setup re-solved and compared field by field "
                                       "before its code revision was stamped (the xmax167 setups rebuilt)"),
        ("E2p", "e2_converter_probe.json", "audit round 1 probes: converter checks on the probe plans (NY, MN, CA, NJ, "
                                           "OR, MN under S2, BU-4 r0/r1, SR-3_r1; SR-5_r3 owl_failed, reported)"),
        ("E3p", "e3_meanpath_probe.json", "audit round 1 probes: mean-path bars"),
        ("E4p", "e4_data_probe.json", "audit round 1 probes: data checks with state income tax (CA, MN, NJ, NY, OR) "
                                      "against Owl's st_T_n within $1 a year"),
        ("E7p", "e7_owl_pinned_probe.json", "audit round 1 probes: Owl pinned to V0's mean-path decisions"),
        ("E11p", "e11_retainer_probe.json", "audit round 1 probes: Roth floor"),
    ]
    reported = [
        ("vm4_miss_rate", "vm4_miss_rate.json", "VM4 guard cuts and misses on the 8 M1 records and 52 singles "
                                                "(evidence for the owner's threshold decision)"),
        ("mapping_offsets", "mapping_offsets.json", "survivor SS against the record's split; T6 offsets per record"),
        ("setup_facts", "setup_facts.json", "convergence, gaps, first-year conversions, survivor years per setup"),
        ("audit_round1", "audit_round1.json", "the 13 audit issues and their verdicts"),
    ]
    for cid, f, what in spec:
        d = load(f)
        rows[cid] = {"ok": verdict(d), "file": f"checks/out/{f}", "what": what}
        if d and "summary" in d:
            rows[cid]["summary"] = d["summary"]
    e3 = load("e3_meanpath.json")
    if e3:
        rows["E3"]["by_arm"] = {k: {kk: v[kk] for kk in ("cells", "pass", "plain_meets_bars", "owl_loop_meets_bars")}
                                for k, v in e3["by_arm"].items()}
        rows["E3"]["psi_trace"] = {k: e3["psi_trace"][k] for k in ("cells_with_loop_residual", "residual_years_by_kind")}
    rep = {}
    for cid, f, what in reported:
        d = load(f)
        rep[cid] = {"present": d is not None, "file": f"checks/out/{f}", "what": what}
        if d and "summary" in d:
            rep[cid]["summary"] = d["summary"]
    vm = load("vm4_miss_rate.json")
    if vm:
        rep["vm4_miss_rate"]["summary"] = {k: vm[k] for k in ("married_m1", "single_52")}
    sf = load("setup_facts.json")
    if sf:
        rep["setup_facts"]["summary"] = {k: sf[k] for k in ("max_iteration_plans", "monotonic_plans")}
    au = load("audit_round1.json")
    if au:
        rep["audit_round1"]["summary"] = au.get("counts")
    for k in ("E4", "E4p"):
        d = load(rows[k]["file"].split("/")[-1])
        if d:
            rows[k]["summary"] = {"pass_by_arm": d["pass_by_arm"], "state_income_tax": d.get("state_income_tax")}
    st = load("stamp_setups.json")
    if st:
        rows["stamp"]["summary"] = {"counts": st["counts"], "code_rev": st["code_rev"]["rev"]}
    e5 = load("e5_units.json")
    if e5:
        rows["E5"]["summary"] = {"tests": e5["tests"], "passed": e5["passed"], "not_run": e5["not_run"]}
    with open(os.path.join(mc.OUT, "copy_md5.json")) as f:
        cp = json.load(f)
    changed = [p for p, h in cp["files"].items() if md5(os.path.join(cp["source_root"], p)) != h]
    git = {}
    for r in REPOS:
        out = subprocess.run(["git", "-C", r, "status", "--porcelain"], capture_output=True, text=True)
        git[r] = {"clean": out.returncode == 0 and out.stdout.strip() == "", "porcelain": out.stdout.strip()[:500]}
    hard = {"broad_sources_unchanged": not changed, "broad_files_checked": len(cp["files"]), "changed": changed,
            "git": git}
    ok = all(v["ok"] for v in rows.values()) and not changed and all(g["clean"] for g in git.values())
    out = {"ok": ok, "date_pin": mc.DATE_PIN, "checks": rows, "reported": rep, "hard_rules": hard}
    print(json.dumps({k: v["ok"] for k, v in rows.items()}), "broad unchanged:", not changed,
          "git clean:", {r: g["clean"] for r, g in git.items()}, "ok:", ok, "->", mc.jdump(out, "build_checks.json"))


if __name__ == "__main__":
    main()
