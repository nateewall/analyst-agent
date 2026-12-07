# Single-person assumptions in the replay stack, and what a two-person version needs

Read-only map, written 2026-12-07. Nothing under `replay_scope/broad`, the repository or Owl was edited.

Path prefixes used below:

- `B` = `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad`
- `O` = `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/lib/python3.13/site-packages/owlplanner`
- `A` = `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/src/analyst_agent/engines/owl`
- `V` = `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/perf/damping/verify/vcases.py`
- `MC` = `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/benchmark/mccheck_lite/project.py`
- `SK` = `/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/benchmark/skills/retirement-scenario-synth/SKILL.md`

Line numbers are for the files as read. A V6/V7 test may still edit `B/rules/rules.py` and `B/run/grid.py`. MD5 at read time:
`rules.py b44e59ae8ccfa16cc270aa084961bb2c` (mtime 2026-12-07 00:23), `grid.py 76c473108e5cf6f270b6c36d24c8acb1` (00:43),
`replay_base.py 6d70b777e6d127ad848b8ade92715c14`, `cases.py d20b8188b063d42b0ab71e6d04b5ee9e`,
`run_cell.py 52b88999f0b4b46fbe041eb61072b079`, `convert.py 274cf1360833d31eb85ed9b892777c88`.

Probes run (no Owl solve; `perf/cpu.lock` was held by another process, so nothing was solved):
1. Built every vcases couple in memory and printed horizons, first death, filing status, RMD/SS/Medicare years, glide paths.
2. Built a record-like married plan (all money on p1, `spousal_surplus_deposit_fraction` 0, equal horizons).
3. `tax_state.st_schedule` for CA, NY, NJ, OR, MN, TX, FL with one and two people.
4. Spousal-benefit check: `modest_couple` with PIAs [2000, 0].

---

## 1. Summary

1. **The tax tables are already two-person and death-aware.** The replay re-implements Owl's LP rows in numpy. It does not call Owl's LP. It reads its parameters from Owl's own functions, and every one of them is keyed by (N_i, i_d, n_d): `taxParams`, `seniorBonusSchedule`, `filingStatusIndex_n`, `irmaaStatus` and `st_schedule` (`B/rules/replay_base.py:102-132,153-156,173`). Once a two-person plan is accepted, the replay gets these automatically: MFJ brackets and standard deduction, the 65+ add-on per person, the senior bonus count and threshold, MFJ thresholds for LTCG, NIIT and SS taxability, the joint IRMAA table, and the switch to single at the first death. Probe 2 confirmed this: an MFJ standard deduction of 32,200 at gamma=1, MFJ in all 34 years when the horizons are equal, and a joint IRMAA table throughout. Probe 1 confirmed the death case: MFJ years = n_d, and joint IRMAA years = n_d + 2.
2. **The single-person assumptions are elsewhere:**
   - (a) The code reads person 0 from Owl's per-person arrays: `alpha`, `rho`, `zeta`, `x`, `w`, `beta`, `other_inc`, `n595`, Medicare months, and the state exemption cap.
   - (b) The state vector has 4 accounts, indexed by type only.
   - (c) The carryover has no death transfer and no per-spouse deposit split.
   - (d) The rule's per-account steps (RMD, conversion and `xmax`, HSA cap, top-up order) are written for one owner.
   - (e) Cases are refused before any solve, at `B/rules/cases.py:143-145,173-177` and `B/cases/convert.py:103-104`.
   - (f) A few outputs are per person: ages, `truth_phase` decisions, and `owl_pinned` pins.
3. **The married benchmark records do not need a death in the horizon.** SK says `planning_year` is the household's last year (`SK:58,63`). Both people get `life_expectancy = planning_year - own birth year`, so the horizons are equal and Owl sets `n_d = N_n`, `i_s = -1` (`O/plan.py:518-526`). There is then no transfer, no filing switch and no survivor need drop. That matches `MC`, which models no death (`MC:101`, the `people` list, and no death branch).
4. **With one account holder the replay barely changes (Tier 1).** The record gives p1 the pre-tax account (`SK:64`). If the converter also puts taxable, Roth and HSA on p1 and sets `spousal_surplus_deposit_fraction = 0`, p2 holds no account in Owl's plan. Probe 2: `beta_ij[1] = 0`, `eta = 0.0`. The adapter accepted the key: probe 2 built the plan without refusal, though no plan was solved with it. Under these conditions V0-V7 run unchanged on person 0's accounts. Only two values must become household figures: SS = `zeta_in.sum(0)`, and Medicare months summed over both people. This is about 25 lines in `replay_base.py`, plus guards and the converter.
5. **The vcases couples need the full version (Tier 2).** All 7 vcases couples have a first death inside the horizon, with survivor phases of 4 to 27 years. Each spouse glides its allocation over its own horizon, so the two spouses' returns differ (section 4). They need per-(person, type) accounts, a death transfer at the end of year n_d-1, a per-person RMD mask, a per-person `xmax`, and per-person tax extras (penalty, state exemption, taxable yield and gains).

---

## 2. Owl's two-person model: what a two-person replay must mirror

| Owl fact | Where |
|---|---|
| `N_i` = 1 or 2. Filing is single or married, by `N_i`. | `O/plan.py:481-489` |
| `horizons[i] = yob_i + LE_i - thisyear + 1` and `N_n = max(horizons)`. | `O/plan.py:504-505` |
| First death: if the horizons differ, `n_d = min(horizons)` (the first year with only the survivor), `i_d` is the deceased and `i_s` the survivor. Otherwise `n_d = N_n`, `i_d = 0`, `i_s = -1`. Deaths happen at year end. | `O/plan.py:502-526` |
| Survivor spending `chi = 0.60` by default (schema `surviving_spouse_spending_percent` = 60). `xi[n_d:] *= chi`. | `O/plan.py:531`, `O/config/schema.py:260`, `O/plan.py:1546-1552`, `O/spending.py:57-58,67-69` |
| Surplus split `eta = (N_i-1)/2` = 0.5 for a couple: `d_0 = (1-eta) s` and `d_1 = eta s` while both live, then all to the survivor. | `O/plan.py:542`, `O/plan.py:3796-3804`, `O/plan.py:905-913` |
| Beneficiary fractions `phi_j = 1`. With phi < 1, part goes to other heirs at the first death (`partialBequest`). | `O/plan.py:544`, `O/plan.py:7725-7748` |
| Decision variables are per person: `b (N_i,N_j,N_n+1)`, `d (N_i,N_n)`, `w (N_i,N_j,N_n)`, `x (N_i,N_n)`. Household: `e`, `f`, `g`, `m`, `q`, `s`. | `O/plan.py:2961-2974` |
| RMD row per person, **only if `beta_ij[i,1] > 0`**, for `n < horizons[i]`. A survivor who starts with no pre-tax gets **no RMD** on an inherited IRA. | `O/plan.py:3084-3093` |
| RMD factors `rho_in` per person. Table II (joint life) applies while the spouse is more than 10 years younger. | `O/tax_federal.py:1221-1275` (1256-1269) |
| The deceased's `d`, `x`, `w` are pinned to 0 from n_d. | `O/plan.py:3220-3226` |
| `maxRothConversion` is a cap **per person**, so a couple can convert up to 2 x cap. No conversion in each person's last two years alive. | `O/plan.py:3409-3418`, `O/plan.py:3459-3464` |
| Withdrawal limits per person and account. | `O/plan.py:3512-3522` |
| HSA medical cap is **household**: `sum_i w[i,3,n] - m_n <= M_n + other_medical_n`. | `O/plan.py:3524-3536` |
| Carryover per person. At `n = n_d-1` the deceased's row is zeroed and the survivor's row adds `phi_j x` the deceased's grown balance (the deceased's own returns, withdrawals, deposit and conversion). | `O/plan.py:3813-3859` |
| Cash flow: household Medicare `M_n`; SS, other income and withdrawals summed over persons; 10% penalty on `w[i,1]` per person while `n < n595[i]`. | `O/plan.py:3861-3918` (3881-3898) |
| Taxable income: summed over persons, with each person's own taxable yield `fak_in[i,n]` on their own taxable balance. | `O/plan.py:3930-3973` |
| Capital gains `Q_n`: summed over persons, `alpha_i00n * (mu*(b_i0 + d_i - w_i0) + gf_i*w_i0)`. | `O/plan.py:4337-4353`, `O/plan.py:6083-6090` |
| State retirement exemption per person: `st_re[i] <= w[i,1] + x[i]` (+ pension). | `O/plan.py:3207-3217` |
| Roth maturation and early-withdrawal rows are per person (early rows stop at n_d). | `O/plan.py:3229-3295`, `O/plan.py:3297-3330` |
| Allocation glides over **each person's own horizon**. "individual" with the same pair still gives different alphas when the horizons differ. Alpha is 0 after the horizon. | `O/plan.py:2077-2196` (2184-2192) |
| Medicare premiums per person, on household MAGI from 2 years back. Joint IRMAA table while `n-2 < min(horizons)`. | `O/tax_federal.py:578-615` (601-613), `O/tax_federal.py:350-363` |
| SS per person, with the spousal top-up while both live and the survivor benefit after the first death. Built into `zeta_in`. | `O/socialsecurity.py:679-787` (700-705, 752, 755, 781-787) |
| maxBequest objective: sum over persons of `b0 + (1-nu) b1 + b2 + (1-nu) b3` at N. | `O/plan.py:4827-4832` |
| `taxParams` drops the deceased from the 65+ add-ons and moves to single tables at n_d. `seniorBonusSchedule` does the same. | `O/tax_federal.py:1051-1112` (1083-1085), `O/tax_federal.py:1115-1137` (1131-1133) |
| `filingStatusIndex_n`: MFJ for `n < n_d`, single after. | `O/tax_federal.py:1169-1177` |
| State schedule takes `(N_i, n_d, i_d)`. `re_cap_in` is per person (NY: 20,000 per person). | `O/tax_state.py:365-438` (410, 430); probe 3 |

What a death year looks like in Owl (from the rows above):
- In year n_d-1 the deceased is alive all year. They take their RMD and their withdrawals, but no conversion (it is one of their last two years).
- At year end their balances move to the survivor.
- From n_d: single tables, `chi` need, survivor SS, one Medicare premium. The IRMAA joint table lasts until n_d+1.

---

## 3. File-by-file inventory

Tier 1 means record-derived married cases: equal horizons (no death), all accounts on p1, `eta = 0`. Tier 2 means general couples: per-person accounts, with or without a first death.

### 3.1 `B/rules/replay_base.py`

| file:line | Single-person assumption | Tier 1 change | Tier 2 change |
|---|---|---|---|
| 22-23 | Docstring: "Single person only ... Couples need the first-death transfer, filing status switch and spousal survivor benefits." The filing switch and survivor SS actually come from Owl's tables and `zeta_in` (section 2). | Update the docstring. | Same. |
| 33 | `ACCOUNTS` has 4 types; accounts are indexed by type only. | None. | Index by (person, type), or flatten to `k = 4i + j`. |
| **94** | `assert p.N_i == 1`: **the refusal**. | Replace with guards. Add: `n_d == N_n`; `beta_ij[1] == 0`; `b_ijn[1] == 0`, `w_ijn[1] == 0`, `x_in[1] == 0`, `d_in[1] == 0` (needs `eta = 0`); alpha equal across persons. | Remove. Keep the guards that stay true: `phi_j == 1` (no partial bequest, `O/plan.py:7726-7748`) and `not etaOptimize`. |
| 96-100 | Asserts on omega, netinv, piBar, spiaBar, Lambda, qcd, kappa and gain_fraction use `np.any` over all persons. | Already two-person safe. | Same. `pension_couple` is refused here (pension). |
| 102 | `tx.taxParams(p.yobs_tax, p.i_d, p.n_d, ...)` | Already MFJ, switches at n_d. | Same. |
| 103 | `seniorBonusSchedule(..., i_d, n_d, N)` | Already: count of people 65+ alive, threshold by status. | Same. |
| 104, 153-156 | `status = filingStatusIndex_n(p.N_i, p.n_d, N)` gives `cg_unit`, `niit_thr`, `ss_lo/hi` per year. | Already MFJ / switch. | Same. |
| 105-132 | `st_schedule(states, p.N_i, p.n_d, ..., i_d=p.i_d)`: state brackets, deduction and credits are by filer. `st_re_a/b` have shape (N_i, N) (120). | Already. | Same. |
| 134, **171** | `months = medicareMonths(...)` has shape (N_i, N), but `med_frac = months[0] / 12`: **Medicare for one person**. | `med_frac = months.sum(0) / 12`. This is exactly Owl's `mediCosts` (`O/tax_federal.py:601-613`): each person pays `frac_i * medical_n * (B0 + cum fees to tier)`, and the tier is household. | Same. Months drop to 0 after each person's horizon (`O/tax_federal.py:397-434`). |
| **140** | `alpha = alpha_ijkn[0]`: person 0's allocation. | Assert `alpha[0] == alpha[1]`, or that p2 is empty. | `alpha (I, J, K, N)`. |
| **144** | `n595 = n595[0]`: the penalty clock for person 0. | Fine: only p1 holds pre-tax. | Per person `(I,)`. |
| **145** | `rho = rho_in[0]` | Fine (p1 owns pre-tax; RMD only from p1, as in `MC:170`). | `rho (I, N)` plus `rmd_on (I, N) = beta_ij[i,1] > 0 & n < horizons[i]` (Owl quirk). |
| **146** | `zeta = zeta_in[0]`: **one SS stream**. | `zeta_in.sum(0)` (Owl sums persons, `O/plan.py:3881-3891`). | Same. |
| 147 | `xi = xi_n` includes the `chi` survivor drop. | No drop (n_d = N_n). | Automatic. Decide whether to keep Owl's 60% (section 6). |
| 172-176 | `med_excess`; `med_status = irmaaStatus(p.horizons, n)` (joint while n-2 < min horizon); `nfrozen`. | Already. | Already. |
| **177-181** | `x_plan = x_in[0]`, `w_plan = w_ijn[0]`, `b0 = beta_ij[0]` | Fine under the guards. If `eta = 0.5` is kept, sum taxable, Roth and HSA over persons (exact when alphas are equal and phi = 1). | `(I, N)`, `(I, J, N)`, `(I, J)`. |
| **182** | `other_inc = other_inc_in[0]` | `.sum(0)` | `.sum(0)` (household in Owl's rows). |
| 183-184 | `other_med_k`, `med_rate` | Already household scalars. | Same. |
| **185** | `yob = yobs[0]` | Add `yob2`, `horizons`, `n_d`, `i_d`, `i_s`. | Same, plus `phi`, `eta`. |
| 196-213 | `medicare()`: `med_frac[n] * g * med_excess * (fee_b0 + cum[tier])` on household MAGI, joint/single table by `med_status`. | Correct once `med_frac` is summed. | Same. |
| 223-278 | `year_taxes(P, n, g, gamma_p, tau, fak, cgr, b_tx, w0, w1, x, d, magi2)` takes scalars per path. **225** `a_stock = alpha[0,0,n]`; **226** `held = b_tx - w0 + d`; **227** `interest = fak*held`; **228** `Q = mu*held*a + cgr*w0*a`; 230 `non_ss = w1 + x + interest + other`; **252** penalty from `n595[0]`; **265-267** state exemption `min(st_re_a[0,n], w1 + x)`, person 0's cap only. | No change: p1 holds everything. | Pass per-person `held_i`, `w_i0`, `w_i1`, `x_i`. Interest = `sum_i fak_i held_i`; `Q = sum_i alpha_i00 (mu held_i + cgr w_i0)`; penalty = `sum_i 0.1 w_i1 [n < n595_i]`; state `st_re = sum_i min(cap_i, w_i1 + x_i)`. Everything else stays household. |
| 281-398 | `replay()` (R0 prototype). The carryover at 370-379 is commented "single person". | Leave single-only, but add an explicit `assert P is single`. Not used by V0-V7. | Same. |
| 406-447 | `sustainable_spending` and `figures` (R0 only) | Leave. | Leave. |

### 3.2 `B/rules/rules.py`

| file:line | Single-person assumption | Tier 1 | Tier 2 |
|---|---|---|---|
| 93-117 `rule_params` | 96 `b = plan.b_ijn[0]`; 102 `fx = x/b1`; 103 `fw = w/b`; 104-105 `mix`; 110 `d_plan = d_in[0]` (stored, never read elsewhere); 112 `xmax` scalar. | No change (p2 empty). | `fx (I, N)`, `fw (I, J, N)`, with the plan-edge rule per (i, j). Aggregate taxable, Roth and HSA when alphas are equal (section 5.1). |
| 111 | `O_plan = plan.G_n + plan.e_n` | Household already. | Household already. |
| 116 | `tau_exp` | Generic. | Generic. |
| 120-125 | `with_medical_shock` | Generic. | Generic. |
| 131-139 `order_fill` | `rooms (P, 4)`, order over the 4 types. | No change. | Generic over columns. Give orders over flattened (i, j). |
| 149 | `Year.inc = zeta[n]*g + other_inc[n]` | Correct once zeta is summed. | Same. |
| 155-172 `start_of_year_view` | **166** `fak` from `P.alpha[0, 1:, n]` (person 0's taxable yield); 168 `cgr` (person-agnostic). | No change. | Per-person `fak_i`. |
| 174-181 `hsa_room` | Household cap (`rb.medicare` + `other_med_k`). | Correct once `med_frac` is summed. | Same; Owl's cap is household. |
| 183-186 `taxes` | Passes `b[:,0]`, `w[:,0]`, `w[:,1]`, `x`. | No change. | Pass per-person arrays, or sums plus per-person extras. |
| 188-190 `cash` | `inc + w.sum(axis=1) - T` | No change. | Sum over all (i, j). |
| 192-235 `fill` | Generic in E. `np.where(active[:, None], wn, w)` (219, 233) assumes 2-D `w`. | No change. | Works if `w` is flattened to (P, K). |
| 237-270 `pretax_to_target` | `ww[:,1] = p1`, `x = 0`; `O = magi - Q`. | No change. | Ordinary income depends only on the **household** pre-tax outflow, so keep it household. Bounds: `lo` = household RMD, `hi` = household pre-tax balance. The caller splits the result. |
| 276-411 | R0n to R7 (single). R7 is used by `run_cases.mean_path_check` (`B/cases/run_cases.py:141`). | Keep as is (they read person-0 `P`). | Keep single-only, with an assert. |
| 599-650 | `Settings`, `Variant`; `order=(0,1,3,2)` over types. | No change. | Type order plus a within-type person order. |
| 652-702 | `ACCT`, `EVENTS`, `PP_EVENTS` per type. | No change. | Report per type summed over persons; add new events (section 5.12). |
| 759-853 `rule_variant` | Every step is written for one owner (section 5). | No change. | Rewrite in (i, j). |
| 856-861 `_ordinary_income` | Passes `w[:,0]`, `w[:,1]`, `x`. | No change. | Per person / sums. |
| 864-931 `_record` | Per-type loops: 884 `R.b_plan[:, n]`; 886-899 per account and plan edge; 904 `w_share[:,3]`; 909 `V.order.index(3)`; 916 `take[:, j]`; 930 `rooms[:,1]`. | No change. | Sum over persons per type, plus a per-person split where it matters (RMD, `xmax`). |
| 934-1038 `replay_v` | 944 `Ret = einsum(P.alpha (4,4,N), tau)`; 945 `fak` from `alpha[0]`; 948 `b = tile(b0)` (P, 4); 957-958 `fail_*` (P, 4); 982-987 one deposit `d` to the single taxable account; 1016-1025 carryover per type with **no death transfer**; 1028 estate. | No change. | Per-person `Ret (P, I, J, N)` and `fak (P, I, N)`. Split `d` by `eta`, and to the survivor after n_d. Carry over per person, then at `n == n_d-1` move `phi_j x b[i_d]` to `b[i_s]` and zero `b[i_d]`. Estate is the sum over persons. Return household per-type balances, plus per person. |
| 989, 601 | Success test `spend < need*(1 - 2e-5)`; `need = need0*g*xi[n]/xi[0]` (975). | No change. | No change; xi carries `chi`. |
| 1041-1109 | `spending_v`, `figures_v` | Generic. | Generic. |

### 3.3 `B/rules/cases.py`

| file:line | Assumption | Change |
|---|---|---|
| 9, 68-75 | Docstring and `Excluded`: a married record is refused. | Allow couples; keep `Excluded` for the scope limits that remain (pension, death when Tier 2 is not built). |
| **143-145** | A married spec id raises `Excluded` ("the replay has no couple support"). | Look up the married manifest (`replay_scope/married/...`) instead. |
| **173-177** `check_single` | `len(case.names) != 1` raises `Excluded`. Called at 184 and 284. | Rename to `check_supported`. Accept two names. Tier 1: refuse when horizons differ. |
| 216-224 `xmax_option` | One number. Owl applies it **per person** (`O/plan.py:3413-3418`). | Keep the number; document and apply it per person in the rule. |
| 254-270 `_plan_info` | `plan.w_ijn[0]`, `plan.b_ijn[0]`, `R.P.b0[3]` | Sum over persons and add per-person facts. |
| 346-352 | `tau_exp` fill | Generic. |
| **384** | `zeta=sp.zeta_in[0, :N]` in the `social_security_cut` swap. | `.sum(0)`. |
| 389 | Tax tables swap via `rb.tax_tables`, which uses `i_d`, `n_d`. | Generic. |
| 60-64, 373-374 | `longer_life` is excluded. For couples it would also move n_d (both life expectancies shift, `A/case.py:244-245`). | Keep excluded. |

### 3.4 `B/rules/run_cell.py`

| file:line | Assumption | Change |
|---|---|---|
| 97, **105** | `first_fail_age = year0 + ff - yob`: p1's age. | Keep (as household "age of p1"). Add `first_fail_spouse_age` and `first_fail_after_first_death = ff >= n_d`. |
| 112-124 | Per-path balances by 4 accounts (`_by_acct`). | Keep household per-type sums, so `B/analysis/extract.py:58,89,223` keeps working. Add a per-person block. |
| 127-131 | `birth_year`, `age0`, `hsa_start = b0[3]` | Add `spouse_birth_year`, `spouse_age0`, `n_d`, `first_death_year`, `i_d`. Use the household HSA. |

### 3.5 `B/rules/truth_cell.py`

No single-person code found. It calls `core.simulate`, `core.pins`, `core._many` and `core.case.build`, and these loop over persons (`A/core.py:249-254` strategy per person, 280-299 pins per person). Success uses `T*(1-1e-6)` (`B/rules/truth_cell.py:78,97`; `A/core.py:381`). Couples' LPs have twice the per-person variables. Their solve time on paths was not measured.

### 3.6 `B/rules/owl_pinned.py`

| file:line | Assumption | Change |
|---|---|---|
| 24-31 | Pins withdrawals of person 0 only (`vm["w"].idx(0, j, n)`). | Loop over persons. |
| 47-48 | `myRothX_in[0]`, `rothXfixed_in[0]` | Per person. |
| 64 | `r["x_n"][0]`, `r["w_n"][0]` from R-rule replays. | Per-person replay outputs. |

The broad run does not use this file (`B/rules/replay_report.md:60`). It is the template for the pinned check (c), so a two-person check needs this change.

### 3.7 `B/cases/convert.py`

| file:line | Assumption | Married need |
|---|---|---|
| 1-52 | One person "Client", sex F, `LE = planning_year - birth_year`, files single, PIA for one, `netSpending = expenses + health - B0`, `other_medical = health - B0` (one Medicare premium). | See below. |
| **103-104** | Refuses `filing_status == "married"` or a `spouse_birth_year`. | Accept married. |
| 132-160 `mapping` | 138 `b0` is one base premium; 141 Medicare year of p1; 154-155 need and other medical; 159 `filing_status_owl: "single"`. | Two people (below). |
| 163-208 `record_to_doc` | Lists of length 1 (175-189); allocation `generic` has one pair (193-195). | Lists of length 2; one constant pair per person. |

What a married converter needs:
- **People.** Names: two. Sexes: the record has none; Owl's default for two is `["M","F"]` (`O/plan.py:499`). Birth dates: both 15 January.
- **Life expectancy.** p1 gets `planning_year - birth_year`; p2 gets `planning_year - spouse_birth_year`. The horizons are equal, so there is no death and no survivor need drop, as in `MC`.
- **Balances.** Pre-tax goes on p1 (`SK:64`). Put taxable, Roth and HSA on p1 too, with `spousal_surplus_deposit_fraction = 0` (`O/config/schema.py:90`, `O/config/plan_bridge.py:89`). Owl then never opens an account for p2 (probe 2).
- **Social Security.**
  - `MC:91-95` splits `ss_income` as p1 `1-share` and p2 `share` (p1 gets all when share = 0). Each claims at `ss_age` in their own year (`MC:95`, `SK:58`).
  - **Owl adds a spousal top-up whenever p2's PIA is below half of p1's** (`O/socialsecurity.py:781-787`). In probe 4, PIAs [2000, 0] gave p2 $12,000 a year. In probe 2, PIAs [3000, 1000] gave p2 $18,000 at 70 against $14,880 of own benefit.
  - The married specs draw `spouse_salary_share` in [0, 0.5] (or fix it at 0 in BU-4), so most draws get a top-up.
  - The converter must calibrate the PIAs, or the household SS differs from the record. A sibling probe (`.../married/map/probe_ss.json`) measured up to +37% of lifetime SS under a naive split.
- **Medicare premiums.** Both people pay once each is 65 or older. `netSpending = expenses + health - 2*B0` and `other_medical = health - 2*B0` match the record once both are on Medicare. In the years when only p1 is (p2 is 0 to 4 years younger), the need is B0 below the record. This is the same kind of gap as the single pre-65 gap.

### 3.8 `B/cases/load.py`

Generic: it rebuilds from the record through `convert` (`B/cases/load.py:58-64`). It refuses another plan year (`B/cases/load.py:52-55`). It needs a married manifest and a married `convert`.

### 3.9 `B/cases/catalog.py`

- 24 `SINGLE_SPECS`. Add `MARRIED_SPECS` with the 12 specs.
- 27-29 `VCASES_SINGLE`. Add a couples list (section 4).
- Record draws (`draw_records`, 54-58) are generic.

### 3.10 `B/cases/run_cases.py`

| file:line | Assumption | Change |
|---|---|---|
| 58-59 | Skips non-single specs. | Include married. |
| 78-79 | Asserts the vcases singles. | Add couples. |
| 176-178, 192 | `zeta_in[0]`, Medicare year from `yobs[0]` | Per person / sum. |
| 183 | `filing_status` from `N_i` | Fine. |
| 186-188, 190, 194 | `beta_ij[0]`, `ssecAges[0]`, `alpha_ijkn[0,0,0,0]` | Per person. |
| 100-122 `plan_summary` | `x_in[0]`, `w_ijn[0]` (`M_n` is household) | Sum, plus per person. |
| 136-152 `mean_path_check` | Rule R7 and `x_in[0]` | Use V0 for couples, and sum `x`. |

### 3.11 `B/run/grid.py`, `B/run/replay_phase.py`, `B/run/truth_phase.py`

- `grid.py:42-52` reads `B/cases/manifest.json`, and `REPLAY_OUT`/`TRUTH_OUT` are under `B/raw` (25-28). A married run needs its own paths. This module may not be edited, so copy it. There is no person logic otherwise (55-69).
- `replay_phase.py`: no person logic. It calls `run_cell.cell` (71).
- `truth_phase.py:52-53` records `x_in[0]` and `w_ijn[0]`. The decision arrays at 64-71 have shapes (P, N) and (P, 4, N). Make them per person: (P, I, N) and (P, I, 4, N).

---

## 4. The vcases cases

How the singles were built: each `vcases.CASES[name]()` overrides named sections of the demo fixture `job_loss_at_58_owl` (`V:40-55`; fixture at `.../integrate/src/analyst_agent/fixtures.py:58-101`). The fixture gives:
- retired, no wages;
- MN by default;
- flat spending profile, maxBequest with `netSpending`;
- heirs' rate 30%, `maxRothConversion` $100k;
- an "individual" glide from 60/40 to 40/60 (stocks/Baa) over the person's own horizon.

Singles are checked against the file in `B/cases/run_cases.py:78-79`.

Two-person vcases exist. From probe 1 (in memory, no solve, plan year 0 = 2026):

| case (`V` line) | ages at start | LE | horizons | N | n_d | dies first | survivor years | notes |
|---|---|---|---|---|---|---|---|---|
| `couple_doc` (`.../perf/capabilities/common.py:38-67`) | 58, 60 | 92, 88 | 35, 29 | 35 | 29 | Sam (i=1) | 6 | p0 under 59.5 in year 0 (`n595 = [1, 0]`); both hold pre-tax 900k / 600k |
| `tests_couple` (57-67) | 62, 66 | 92, 88 | 31, 23 | 31 | 23 | Sam | 8 | household SS 57,776 drops to 31,200 at n_d |
| `couple50` (195) | 62, 66 | 111, 103 | 50, 38 | 50 | 38 | Sam | 12 | |
| `big_ira_couple` (81-91) | 72, 71 | 89, 93 | 18, 23 | 23 | 18 | Lee (i=0) | 5 | pre-tax 3.0M / 2.0M; `xmax` $200k per person |
| `modest_couple` (105-115) | 69, 70 | 91, 88 | 23, 19 | 23 | 19 | Chris (i=1) | 4 | |
| `age_gap_couple` (143-153) | 74, 54 | 86, 93 | 13, 40 | 40 | 13 | Chris (i=0) | 27 | Jamie under 59.5 until year 6 (`n595 = [0, 6]`); Chris's RMD uses Table II (20-year gap); Jamie's SS starts at n_d |
| `pension_couple` (156-168) | 66, 63 | 87, 91 | 22, 29 | 29 | 22 | Pat (i=0) | 7 | non-indexed pension: refused by `replay_base.py:96-97` (`piBar_in`) |

All seven:
- have a first death inside the horizon;
- use `chi = 0.6`, `eta = 0.5`, `phi = 1`;
- hold **no HSA**;
- have pre-tax in **both** names, so RMDs, conversions and caps are per person, and the survivor inherits pre-tax. Each survivor started with pre-tax, so Owl keeps their RMD row.
- use `ALLOC2` (`V:36-37`, the same pair for both), but the glides run over different horizons, so the alphas differ. tests_couple at n=22: stock share 0.458 against 0.409. At n_d-1 the deceased's share is about 0.41 against the survivor's 0.44 to 0.54.

So the vcases couples exercise the death machinery (Tier 2) but not the HSA. The record-derived married specs exercise MFJ, two Medicare premiums, SS split and spousal top-up, and the HSA, but no death. The two sets complement each other.

The married benchmark specs (`.../integrate/benchmark/ranges/specs/<ID>_record_params.yaml`):
- **Shared features:**
  - `filing_status` married;
  - spouse 0 to 4 years younger;
  - `planning_year = birth_year + 95`;
  - no contributions, no inherited IRA, basis 0;
  - HSA $0 to $30k;
  - one constant asset mix.
- **p1 birth years:** 1956-1959 (BU-4), 1960-1966 (others).
- **States:**
  - IV-5 and SR-5 draw CA, NY, NJ, OR or MN. NY has a $20k per-person retirement exemption in Owl (probe 3). The single runs already covered NY through BU-5 (3 cases).
  - The others draw no-tax states.
- **Spec-specific notes:**
  - BU-4 has Roth of $0.9M to $1.5M and expenses of $150k to $165k.
  - The SR specs are shortfall-risk. All 8 single SR-4 draws were Owl-infeasible (`B/cases/convert_report.md:109`); the married SR specs may be too (not solved).

---

## 5. Points to watch, in detail

### 5.1 Shares `fw`, `fx` over accounts (person, type)

Owl's decisions are `w_ijn[i,j,n]`, `x_in[i,n]` and `b_ijn[i,j,n]` (`O/plan.py:2962-2974`), so the shares generalize to `fw[i,j,n] = w/b` and `fx[i,n] = x/b[i,1]`.

The problem is **LP degeneracy across spouses**. Suppose the alphas are equal and `phi = 1`. Then no Owl row tells p1's taxable, Roth or HSA apart from p2's, except a few per-person rows:
- Roth maturation and early-basis rows (Roth, `O/plan.py:3229-3330`);
- the transfer, which uses the deceased's own returns.

Owl's split of taxable, Roth and HSA withdrawals and deposits between spouses is then arbitrary. Per-person shares on it would be fragile; for example, `plan_edge` fires when Owl moves a draw from p1 to p2 between years.

Recommendation:
- Aggregate taxable, Roth and HSA across spouses whenever the alphas are equal: `fw_H[j,n] = sum_i w[i,j,n] / sum_i b[i,j,n]`.
- Keep pre-tax per person. RMD, `xmax`, the state exemption and the penalty are per person.
- When the alphas differ (vcases couples), keep all types per person, because the returns differ.

The pre-tax split between spouses can also be weakly determined: taxes see only the household sum. Only the future RMD paths, the per-person `xmax` and the transfer tell the spouses apart. Check how stable Owl's per-person pre-tax shares are before relying on them. This is not confirmed: nothing was solved.

### 5.2 Conversions `x`, `xmax`

- Per person: `x_i = min(fx_i b_i1, xmax)` (Owl caps each person, `O/plan.py:3413-3418`).
- The RMD-room cut is per person (`rules.py:781-784`).
- Each person's last two years have `x = 0` in the plan, so `fx = 0`.
- Counter `xmax`: sum over persons.

Tier 1: only p1 holds pre-tax, so this is unchanged.

### 5.3 RMD factor `rho`

- Use `rho_in[i,n]` times `b[i,1]`, times the mask `rmd_on[i,n] = beta_ij[i,1] > 0 and n < horizons[i]`. This mirrors Owl exactly (`O/plan.py:3084-3093`).
- **Owl quirk:** a survivor who starts with no pre-tax inherits the IRA with no RMD. In Tier 1 with a death variant, if p1 dies first, p2 would then hold all the pre-tax with no RMD.
- Mirror the quirk so the replay stays comparable with the Owl truth, and count it (section 5.12).
- Table II for a spouse more than 10 years younger is already inside `rho_in`.

### 5.4 Income target `O_plan`

`plan.G_n + plan.e_n` is household (`rules.py:111`). After n_d it reflects single brackets and the `chi` need. No change.

### 5.5 `Year.pretax_to_target`

Keep it household. Ordinary income `O = magi - Q` depends on the pre-tax outflow only through the household sum `sum_i (w_i1 + x_i)`. The penalty and the state exemption are not in O. Interest and Q do not depend on `w1`.

What changes is the caller (step 3 of V0, `rules.py:802-812`). It must split `over` across persons:
1. Cut conversions first. Both persons are candidates; the order is a rule choice (section 6).
2. Then cut withdrawals above each person's RMD.

Tier 1: one owner, so the split is trivial.

### 5.6 `Year.start_of_year_view`

`fak` becomes per person: `fak_i = alpha[i,0,1:,n] @ max(0, te[n,1:])`. `cgr` is the same for both (Owl's legacy gain coefficient does not depend on i, `O/plan.py:6083-6090`).

### 5.7 `Year.hsa_room`

The cap is household (Owl `O/plan.py:3524-3536`). It is correct once `med_frac` sums both people's months.
- Step 1: cap the **sum** of the per-person HSA shares, either proportionally or in a person order.
- Top-up: share the household room left.
- Tier 1: the HSA is on p1 only, so nothing changes.

### 5.8 `Year.fill` and `order_fill`

`fill` is generic in the scalar E. Flatten (i, j) to k = 4i + j so that `w` stays (P, K); `np.where(active[:, None], ...)` at 219 and 233 then still works. `order_fill` takes any column order.

The V0 order becomes, for example:
- `taxable(p1, p2)`;
- `pretax(...)`, with the person order a rule choice;
- `HSA(p1, p2)`, capped jointly;
- `Roth(p1, p2)`.

V7's slot A (pre-tax within the cap room L) becomes household L, split across persons' pre-tax rooms.

### 5.9 Tax function

- **It is a re-implementation**, not Owl's code. `replay_base.py:14-20` says so, and the rows are at 223-278.
- Parameters come from Owl's functions, evaluated once at gamma = 1 (and gamma = 2 for the state schedule) and scaled by the path's g.
- It can do MFJ and the switch to single **today**, because the tables it reads are per year and keyed by n_d.
- What is not two-person: `med_frac` (171), the person-0 alpha (225-228), the person-0 penalty (252), and the person-0 state exemption (265-267).
- The Medicare and IRMAA formula (196-213) matches `mediCosts` once months are summed: same tier for both, one MAGI.
- The SS taxability worksheet (231-236) takes household SS with the per-year status thresholds, which is Owl's `compute_social_security_taxability` (`O/tax_federal.py:284-347`).

### 5.10 Per-path market returns

`rates (P, N, 4)` holds S&P, Baa, T-notes and inflation.
- `gamma = cumprod(1 + infl)` (`rules.py:941-942`); `s = gamma/gamma_plan` (943).
- `Ret = einsum(alpha (4, 4, N), tau)`: the cash class earns inflation (944).
- `fak` = taxable alpha on bonds and cash times `max(0, tau)` (945; Owl `O/plan.py:3933`).
- `cgr = max(0, prev S&P - mu)`, with year 0 wrapped to the last year (946-947; Owl `O/plan.py:6083-6090`).

For couples, the same path drives both spouses, with per-person alpha: `Ret (P, I, J, N)` and `fak (P, I, N)`. After a person's horizon their alpha is 0 (`O/plan.py:2184-2192`), but their balance is 0 by then, after the transfer.

### 5.11 Success test and per-path outputs

- Success: `spend < need*(1 - 2e-5)` in any year fails the path (`rules.py:601,989`). `need = need0*g*xi[n]/xi[0]` (975).
- For couples, `xi` carries the `chi` drop after n_d, so the need falls to 60% for the survivor. Owl's truth uses the same profile (maxSpending on `g_n[0]` with the profile), so the two stay comparable.
- The bisection (`spending_v`, 1041-1059) scales the whole profile. No change.
- Per-path outputs (`run_cell.py:99-124`): keep household per-type sums. Add spouse ages, a flag for a first failure before or after the first death, and the transfer amount.

### 5.12 Counters

`Counters` is generic (`rules.py:721-756`). The per-type events can be summed over persons. New events:

| Event | Meaning |
|---|---|
| `death_transfer` | Dollars moved at n_d-1. |
| `survivor_rmd_unmodeled` | Inherited pre-tax with no Owl RMD row; $ = `rho * b`. |
| `income_cap_cut_p1` / `income_cap_cut_p2` | Cap cut per person. |
| `xmax_p1` / `xmax_p2` | Conversion cap hit per person. |
| `hsa_cap_joint` | The joint HSA cap split. |
| `deceased_share_after_death` | Should be 0; a sanity check. |

`PP_EVENTS` would carry the death and cap-split events.

### 5.13 Carryover, deposits, estate

Per person:
- `b_i0' = (1+R_i0)(b_i0 - w_i0 + d_i)`;
- `b_i1' = (1+R_i1)(b_i1 - w_i1 - x_i)`;
- `b_i2' = (1+R_i2)(b_i2 - w_i2 + xnet x_i)`;
- `b_i3' = (1+R_i3)(b_i3 - w_i3)`.

Deposits: `d_0 = (1-eta) d` and `d_1 = eta d` while both live (`O/plan.py:3796-3800`); all to `i_s` from n_d (3801-3804).

At the end of `n_d-1`: `b[i_s] += phi * b[i_d]` (both already grown), then `b[i_d] = 0` (3823-3858).

Estate: the sum over persons (`O/plan.py:4827-4832`). Assert `phi == 1`, otherwise Owl adds a partial bequest at n_d (7725-7748).

---

## 6. Rule decisions a two-person version must make

These only arise in Tier 2, when both spouses hold pre-tax or after a transfer. Tier 1 with one account holder needs none of them.

1. **Income-cap cut across spouses.** Options: pro rata to each person's conversion and then to the withdrawal above the RMD; the older spouse first (larger future RMD factor); or the younger first.
2. **Pre-tax order in the top-up.** Older first, pro rata to balances, or follow Owl's year-n split. For V7, decide how the household cap room L is split.
3. **HSA joint cap.** Pro rata or by person order. It is irrelevant when the HSA has one owner.
4. **Survivor RMD quirk.** Mirror Owl (no RMD on an inherited IRA when the survivor had no own pre-tax) to stay comparable, or apply the real rule and report the gap.
5. **Survivor need (`chi`).** Owl's default is 60%. The record has no death, and the vcases couples use 60%. A death sensitivity variant of a married spec has to choose (`surviving_spouse_spending_percent`).
6. **A first-death variant for record specs.** It is optional. It needs a death-year assumption, for example p1's life expectancy from a mortality table. This is a modelling choice, not in the record.

Whether the **rule itself** needs refinement for married households (for example, the cap reading MFJ brackets, or two staggered Medicare starts) cannot be settled from code. It needs the pilot run against the Owl yardstick.

---

## 7. Size of the change

**Tier 1** (record-derived married specs: no death, one account holder, `eta = 0`). About 170-210 lines in roughly 9 functions:

| File | Change | Lines |
|---|---|---|
| `replay_base.params_from_plan` | Guards plus `zeta`, `other_inc` and `med_frac` sums, spouse fields | about 25 |
| `rules.py` | None, if p2 is empty. Otherwise aggregate taxable, Roth and HSA in `rule_params`. | 0, or about 10 |
| `cases.py` | `check_single`, married lookup, SS swap, `_plan_info` | about 15 |
| `run_cell.py` | Spouse ages and death fields | about 10 |
| `convert.py` | Married mapping, SS calibration, two premiums | about 80-120 |
| `catalog.py` / `run_cases.py` | Married lists and facts | about 35 |
| `truth_phase.py` | Per-person decisions | about 6 |

Checks:
- singles still bit-identical (V0-V7, a few cells, counters on);
- V0 on Owl's mean path for each married case funds the need, with heirs within about 0.5%;
- Owl pinned to V0's mean-path decisions lands at the need.

**Tier 2** (per-person accounts, first death). About 550-650 lines in roughly 15 functions:

| Area | Lines |
|---|---|
| `params_from_plan` restructure | about 60 |
| `year_taxes` | about 30 |
| `Year` | about 40 |
| `rule_params` | about 30 |
| `rule_variant` rewrite | about 120 |
| `_record` plus new events | about 80 |
| `replay_v` (returns, deposits, transfer, outputs) | about 70 |
| `run_cell` | about 30 |
| `owl_pinned` / `truth_phase` | about 25 |
| Cases, converter and catalog for vcases couples | about 60 beyond Tier 1 |

Extra checks: the replay's balances at n_d against Owl's `b_ijn` on the mean path; mean path for the 6 vcases couples that are not pension cases.

Both tiers must be built as a copy under `replay_scope/married/` (as broad copied rules_hsa). Take the copy after the V6/V7 test stops editing `rules.py`, or diff against the MD5 above.

---

## 8. Main risks

1. **SS calibration.** Owl's automatic spousal top-up (`O/socialsecurity.py:781-787`) makes household SS differ from `MC`'s share split unless the converter calibrates the PIAs. It can be large (probe 4: +$12,000 a year for a zero-PIA spouse).
2. **Survivor RMD quirk** (`O/plan.py:3085`). With a death and a survivor who started with no pre-tax, Owl and the true RMD rules diverge. The replay must pick one.
3. **Spouse split degeneracy.** Owl's split of withdrawals and deposits between spouses is not pinned down by its LP when the alphas are equal (section 5.1). Per-person shares would replay noise. Aggregate where exact.
4. **Different glides per spouse** (vcases couples). Aggregating there changes returns. Per-person accounts are needed.
5. **Per-person caps.** `xmax` is per person (household up to 2 x cap). The NY $20k exemption is per person. The penalty is per person (couple_doc and age_gap_couple have a spouse under 59.5).
6. **Death-year timing.** The deceased draws and takes the RMD in n_d-1. The transfer uses their own returns. The IRMAA joint table persists until n_d+1. The need drops to `chi`. An off-by-one at n_d moves balances by a whole year of returns.
7. **Infeasible specs.** The married SR specs may be Owl-infeasible at the need, as SR-4 was. Pick IV-1, IV-2, BR-7 or BU-4 for the pilot (not solved).
8. **Cost of the yardstick.** A couple's LP has twice the per-person variables. The Owl truth will be slower than the 25-40 s per 100-path cell measured for singles (not measured).
9. **Concurrent edits.** The V6/V7 test may change `B/rules/rules.py` and `B/run/grid.py` while the copy is being taken.

---

## 9. Not confirmed

- No Owl solve was run, because the CPU lock was held. These are therefore not confirmed:
  - that Owl solves the married specs at the need;
  - how stable Owl's per-spouse splits are;
  - that a two-person V0 reproduces Owl on the mean path;
  - the truth timing for couples.
- `spousal_surplus_deposit_fraction = 0` passed the adapter and Owl's builder (probe 2: `eta = 0.0`). Its effect on a solved plan was not checked.
- The analysis scripts under `B/analysis` and `B/topup/analysis` were only grepped for per-person fields (`age0`, `first_fail_age`, `fail_start_*`). They were not read in full.
