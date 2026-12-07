"""Edge cases through a2_reference's hook (same checks): HSA plan edge (IV-4_r5), a synthetic pre-tax plan edge
(plan pre-tax balance 0 from year 8 on, share 1), a synthetic large HSA (cap binds), a synthetic huge pre-tax
(RMD above the cap), a synthetic no-income-cap-room state (target 0), and a high need (slot B drawn often)."""
import dataclasses
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/audit")
import a2_reference as A  # noqa  (installs the hook)
from acommon import cases, np, rules, setup, write  # noqa

res = {}


def run(tag, Rp, rates, need_real=None):
    A.STATS.clear()
    A.ST["on"] = True
    for vn in ("V0", "V6", "V7"):
        rules.replay_v(Rp, rates, A.VS[vn], rules.PRIMARY, need_real=need_real, C=rules.Counters(len(rates), Rp.P.N))
    A.ST["on"] = False
    keep = ("py", "py_topup", "false_fail_by_fill", "false_pass_by_fill", "short_unexhausted", "composition_mismatch_gt_1e-6",
            "L_ge_r1_not_bitwise_V0", "L_eq_0_not_bitwise_V6", "monotone_violations", "x_differs_from_V0", "neg_take",
            "take_over_room", "rmd_over_cap_but_L_pos", "cat_rmd_over_cap_with_topup", "cat_slotB_drawn", "py_L_eq_0",
            "py_L_ge_r1", "cat_slotA_partial", "fail_rule", "fail_ref", "short_unexhausted_min_gap_over_gain",
            "short_unexhausted_max_room_left")
    res[tag] = {k: {kk: vv for kk, vv in v.items() if kk in keep} for k, v in A.STATS.items()}
    print(tag, res[tag], flush=True)


rs = setup("IV-4_r5")
rates, R, _ = cases.scenario_inputs(rs, "resampled_history", "mc100")
run("IV-4_r5 optimized resampled_history (plan_edge_hsa)", R["optimized"], rates)
rs = setup("demo")
rates, R, _ = cases.scenario_inputs(rs, "base", "mc100")
Rp = R["optimized"]
N = Rp.P.N
bp = Rp.b_plan.copy(); fw = Rp.fw.copy()
bp[1, 8:N] = 0.0; fw[1, 8:] = 1.0
run("demo synthetic pre-tax plan edge (share 1 from year 8)", dataclasses.replace(Rp, b_plan=bp, fw=fw), rates)
b0 = Rp.P.b0.copy(); b0[3] = 300000.0
run("demo synthetic HSA 300k", dataclasses.replace(Rp, P=dataclasses.replace(Rp.P, b0=b0)), rates)
b0 = Rp.P.b0.copy(); b0[1] = b0[1] * 6
run("demo synthetic pre-tax x6 (RMD above cap)", dataclasses.replace(Rp, P=dataclasses.replace(Rp.P, b0=b0)), rates)
run("demo synthetic cap target 0 (no room)", dataclasses.replace(Rp, O_plan=np.zeros_like(Rp.O_plan)), rates)
run("demo need x1.6 (slot B often)", Rp, rates, need_real=Rp.P.need_real * 1.6)
rs = setup("BU-5_r2")
rates, R, _ = cases.scenario_inputs(rs, "stress_healthcare", "mc100")
Rp = R["base"]
b0 = Rp.P.b0.copy(); b0[3] = 150000.0
run("BU-5_r2 base stress_healthcare HSA 150k need x1.3", dataclasses.replace(Rp, P=dataclasses.replace(Rp.P, b0=b0)), rates,
    need_real=Rp.P.need_real * 1.3)
print(write("a5_edges.json", res))
