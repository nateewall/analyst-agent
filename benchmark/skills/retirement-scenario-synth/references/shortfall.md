# Shortfall drivers

Five claims share one outcome: on the median market path, a household that is still working in 2026 runs out of money before `planning_year`. Each claim names a different cause, and a spec tests whether the agent finds the cause and a fix that works.

| Code | Test id | Cause | Line |
| --- | --- | --- | --- |
| LS | `low_savings_rate` | Saves too little | `savings_rate()` under 0.15, employer match, profit share and HSA included |
| ES | `elevated_spending` | Plans to spend too much | `spending_ratio()` over 0.80 and `savings_need_ratio()` over 0.45 |
| LB | `low_balance` | Has saved too little so far | `balance_ratio()` under 0.75 of the savings-to-salary multiple |
| UB | `underfunded_bridge` | Too little to reach the Social Security claim | 3+ years retired before `claim_year()`, money gone by `claim_year()` + 5 |
| UE | `underfunded_early_retirement` | Leaves work before 55 and pays penalties | `retirement_age()` under 55, penalized withdrawals before 59.5 |

The ES lines follow Fidelity's replacement targets. A standard household spends 80% of its working income in retirement (55% for modest or high earners), and savings fund about 45% of that income, with Social Security covering the rest. A household above both lines plans to spend more than the standard target and needs more from savings than the target assumes. The LB multiple is the usual guideline: 1x salary saved by 30, 3x by 40, 6x by 50, 8x by 60 and 10x by 67. `multiple_target(age)` interpolates it.

**Fires when.** Every claim needs `median_shortfall`: the median-path projection leaves spending unmet in a year before `planning_year`. Then the claim's own cause must be over its line, and its own fix must at least halve the median-path shortfall. The fixes:

- LS: save up to 15% of salary for the remaining working years.
- ES: cut spending to the lower of 80% of salary and Social Security plus 45% of salary.
- LB: the better of saving 5% of salary more, or working two more years.
- UB: the better of retiring up to three years later, or claiming at retirement (62 at the earliest). On every UB spec here only retiring later works; claiming early leaves a lower benefit for life and makes the shortfall about 1.3 to 2.6 times worse on P1, P5 and P7, and up to about 5.5 times worse on P2's small shortfalls. The labels therefore list only "retire later".
- UE: keep working to 55, when the Rule of 55 lets the 401(k) pay out without the penalty.

**Working in 2026.** The five cause tests read only households still working in 2026: `retirement_year`, the last year with wages, is 2026 or later. A retiree whose spending outruns the money is `shortfall_risk`'s job.

**Isolation.** A spec for one claim holds the other four causes healthy with constraints, and by a margin where it can. A cause that sits right at its line makes the record read as that cause's near miss too.

```yaml
- savings_rate() >= 0.165          # not LS (10% past the line)
- spending_ratio() <= 0.76         # not ES; savings_need_ratio() at most 0.42 as well
- balance_ratio() >= 0.80          # not LB
- bridge_years() <= 1              # not UB
- retirement_age() >= 55           # not UE
```

Each cell keeps the constraints that apply; the exact margins are in its block. Several causes can stack up in one record, and then no single fix may halve the shortfall. The P7 composites are built in the narrow band where both fixes still do.

**What a label claims.** The named cause is over its line, and the named fix at least halves the median-path shortfall. It does not claim the named fix is the only one that works. A late, small shortfall is often halved by other fixes too: working two more years halves most of them. Each cell was checked with a counterfactual that moves only its cause's dial back to the healthy side. The plan then lasts, or the shortfall mostly goes away. The pre-retiree LS cells fail that check on their own, so they are built as two-cause records (see LS).

**Outcome selectors.** The LS P1 and P2 specs, LB-1 and the working LB-2 specs constrain `median_depletion_year()`, the year the screen projection runs out; ES, UB, UE and the pre-retiree LB-2 specs use other outcome guards (see each block). A household over one line runs short in only part of the draws, and some run out so early that no single fix halves the shortfall. The screen projection uses a flat 2.6% real return. The checker uses the asset mix's own median return (2.7% to 3.1%), so the two can disagree by a few years. How well the selectors match the full mccheck is untested.

**Cells.** Specs come per household cell, not per persona. The cell is part of the spec id (`LS-1-WS`, `ES-2-PM-H`).

| Cell | Persona | Household |
| --- | --- | --- |
| WS | working_single | Single, 30 to 50 in 2026, salary $60k to $150k, retires at 62 to 67 |
| WM | working_couple | Married, 32 to 50, household salary $100k to $250k, both earn, retires at 62 to 67 |
| PS | pre_retiree_single | Single, 55 to 63, salary $70k to $180k, retires in 1 to 6 years |
| PM | pre_retiree | Married, 55 to 63, household salary $120k to $300k, retires in 1 to 6 years (the cell overrides the `pre_retiree` persona's 52 to 64, $120k to $260k, 1 to 5 years) |
| PS-H, PM-H | as PS and PM | ES only: health costs push spending over the line |

The cells are the space each claim draws from. Most claims can fire alone in only part of it, and each block's header says where its spec narrows and why. UE widens the working cells: it draws ages 45 to 52 and separates at 50 to 54, since the claim needs a separation before 55. Two narrowings recur:

- **Retirement at 64 or later where UB stays quiet.** `bridge_years() <= 1` together with the `ss_bridge` avoid rule (`ss_age` 66 or later) means the last working age is 64 or more. Pre-retiree LS and LB cells are therefore about 59 to 63 (retiring at 64 by 2031 needs age 59 or more), and working cells retire at 64 to 67.
- **Salary under the Roth phase-out avoid line.** `magi_2026()` at most $133,000 single or $222,000 married caps a household that saves 15% to 20% near $140k to $155k single and $235k to $260k married. The ES pre-retiree cells are a deliberate exception: they allow `magi_2026()` up to $140,000 single and $225,000 married ($13,000 and $17,000 under the phase-out start), by deferring more pre-tax, so that high earners can be drawn.

**Household construction shared by the cells.**

- **Saving is drawn as one total and split the way plans work.** In the LS cells a full HSA is used only when it is at most half the saving, and the employer match comes from a real formula (100% up to 3% or 4% of pay, or 50% up to 6%), so it never exceeds the employee's own deferral. The other claims draw `match_percent` (2% to 5%) independently of the deferral, so in a few draws (about 1 in 30 in the PM cells) the match exceeds the employee's deferral, and a full HSA can exceed half the saving. Deferrals are capped at the IRS limit in 2026; the LS cells and the pre-retiree ES and LB cells also cap them at the retirement-year limit (the catch-up falls from $11,250 at 60 to 63 to $8,000 at 64).
- **Social Security uses a bend-point PIA on career-average pay.** For couples, the spousal top-up over the spouse's own benefit gets the early-claiming reduction and no delayed credits. The PM cells draw one-earner couples as a spouse share of exactly 0 (about 30% of draws) and give the rest a spouse share of 0.15 or 0.2 to 0.5; the WM cells always have two earners, with a spouse share of 0.3 to 0.5. There are no token earners.
- **`annuity_ok` has equal odds in the LS cells and the pre-retiree ES cells, not the global 0.8/0.2.** That keeps `income_floor_gap` under 30% of draws. The LB cells fix it false; the working ES cells and the UB and UE cells keep 0.8/0.2.

**Rides along.** Every P1 and P2 lists `median_shortfall` and `shortfall_risk` as present; on P2, `median_shortfall` is marked marginal in the ES, LB and UE cells, and left plainly present in the LS and UB cells, where the outcome is clear and the borderline part is the cause test or its fix. Every P3 lists `median_shortfall` as absent, except the two-cause LS pre-retiree cells, whose P3 lists it and `low_balance` as present. Every UE record except the P3 near miss (separation at 55 or 56, no penalized years) also lists `early_access`, since its penalized pre-59.5 withdrawals are that test's definition. Tax side tests (`tax_torpedo`, `bracket_usage`, `rmd_pressure`, `niit`) are left to the checker's ride-along file, which adds any that fire in 70% or more of a spec's draws.

**How to read a cell block.** Each block below gives the cell's `code`, `cell` and `persona`, then:

- `secondary` (optional): extra secondary scenarios for every slot but P3.
- `outcome_marginal: false` (in `p2`, optional): leaves P2's `median_shortfall` plainly present instead of marginal.
- `p1`: the full `helpers`, `fields` and `constraints`, plus the label's `opportunities` (and `interactions` for a two-cause cell). Opportunity sizes are the 10th to 90th percentile of the fix over 300 draws.
- `p2`, `p3`: only what moves. `set` replaces helpers and fields; `constraints`, when present, replaces the whole list; `opportunities` replaces the P2 label's ; `secondary` gives the P3 label's secondary scenarios.
- The comments are the tuning notes. They cover the household, the key dial, the narrowing, the selector, and rates measured on the prototype harness (80 draws × 3 seeds). The light checker's own run is in `benchmark/mccheck_lite/results/report.md`.

The slots:

- **P1:** textbook. The cause is clearly over its line and the record runs short.
- **P2:** the key dial just inside the line, so the claim fires in some draws and not others. `strength: marginal`, `expected_verdict: marginal`, difficulty 2.
- **P3:** the key dial 10% to 30% past the line on the healthy side, everything else as P1 where the claim allows. The primary is `expected: absent`, there are no opportunities (a P3 label never names a fix, even in the two-cause LS pre-retiree cells, where it lists `low_balance` as present), and the difficulty is 3.
- **P5:** one cell per claim moved to a high-tax state: `state: {choice: [CA, NY, NJ, OR, MN]}`. LS, ES, LB and UE use WS, and UB uses PS. State tax deepens the shortfall, so the claim stays present.
- **P7:** the three composites at the end of this file.
- **P8:** the claim's key field set to `{missing: true}`; the builder draws it as a helper so the hidden household keeps the claim. `expected_verdict: needs_data`. The fields are LS `contribution_pre`, ES `expenses` (`health_expenses` in the PS-H and PM-H cells, where health is what carries spending over the line), LB `balance_pre`, UB `ss_age` and UE `balance_taxable`.

There is no P4, since single and married are separate cells, and no P6, since no record field blocks these fixes.

---

## LS: low_savings_rate

The household saves under 15% of pay, counting the employer match and HSA. On the median path it runs out, and saving 15% for the remaining working years halves the shortfall.

**Working cells (WS, WM): isolated.** Saving is 3% to 9% in P1, 12% to 14.5% in P2 and 16.5% to 19.5% in P3. The balance is 80% to 95% of the multiple and spending 72% to 78% of salary. These households retire at 64 to 67 and claim the year after. A selector is needed:

- **P1:** the screen projection runs out by 90.
- **P2:** it runs out by 95. Retirement is 64 to 65, because savers at 12% to 14.5% who retire at 66 to 67 last.

Without a selector, only about 55% of P1 draws run short: a balance at 80%+ of the multiple carries a low saver a long way.

Attribution is strong:

- Among P1 hits, the 15% fix halves every shortfall. A 5% spending cut halves only about a third, and topping the balance up to 1.0x the multiple about 40% to 50%.
- The same household saving 16.5% to 19.5% passes P1's selector in at most 0.1% of draws.

The selector rejects older and later-retiring savers more, so the age and retirement-age draws are weighted back toward uniform. WM couples aged 46 to 50 stay under-represented (about 13% of draws against 26%).

**Pre-retiree cells (PS, PM): two-cause, with LB.** Six or fewer working years make the 15% fix worth at most about 0.9 years of salary, about the same as a 5% spending cut over 30 retired years. A first round built these cells with a healthy balance and failed the attribution check:

- A 5% spending cut halved 97% to 100% of the LS hits, and two more working years halved all of them.
- The same household saving 16.5% to 19.5% passed the same depletion window about as often.

The window, not the saving rate, picked the shortfall. A pre-retiree who saves 2% to 5% today has usually saved little for years. The pre-retiree cells therefore draw a balance under the LB line as well, 55% to 72% of the multiple. Their labels list `low_balance` as a secondary present, both claims' opportunities and a reinforcing interaction.

- **Each cause checks out as a counterfactual cause.** Among P1 hits, the LS fix alone halves every shortfall. Raising only the balance to 0.80 of the multiple halves every one and removes about 88%.
- **The two are credited jointly, not as the only causes.** A 5% spending cut also halves these late shortfalls.
- **LB's own lever here is working two more years.** Saving 5% more halves only 26% to 43% of hits, and it is inside the LS fix anyway, so the label lists only "work two more years" for LB.
- **Ages and saving bands.** PS is 60 to 63 and PM 59 to 62, with retirement at 64 to 67. Age 59 single rarely passes the window, and every PM draw works through 2031. P2 saves 6.5% to 9% (PS) or 7.5% to 10.5% (PM). Within those bands, whether LS fires depends more on where the depletion year lands in the window, and on salary, than on the saving rate.
- **P3 keeps the window.** It also keeps the low balance with healthy saving of 16.5% to 19.5%, so its label expects LS absent and LB present. The agent has to tell "saves too little now" from "has too little saved". Without the window, about half of these households would last and some would run short with no cause.

**Avoid.** `magi_2026()` at most $133,000 single or $222,000 married. `annuity_ok` has equal odds, and pre-retirees claim 0.5 to 1.9 years after retiring; both keep `income_floor_gap` low, since it concentrates on claims at exactly 66. Couples have the spouse 0 to 2 years younger, so the spouse's share of benefits starts at most 3 years after retirement. `bridge_years()` reads only the primary, so a larger gap would hide a partial bridge.

**Rides along.** `shortfall_risk` fires on every P1 and P2. In P2, more pre-tax saving makes `rmd_pressure` and `bracket_usage` fire in up to about 45% of draws, and `niit` fires in 16% to 25% of WM draws (its threshold is not indexed). `income_floor_gap` stays at 22% or less.

**Opportunity.** `raise_savings` from 2026 through `retirement_year`, sized to bring saving to 15%. On the pre-retiree cells, LB's `delay_retirement` by two years as well.

**P5** on WS. **P8** hides `contribution_pre`, so the saving rate cannot be computed.

### LS WS

```yaml
# LS-1-WS  low_savings_rate, working single, P1 textbook.
# Age 30-50, salary 60k-150k (MAGI under the 133,000 Roth phase-out avoid line caps a low
# saver near 140k), retires at 64-67 and claims the year after (bridge_years <= 1 with
# ss_age >= 66, the ss_bridge avoid rule, rules out retiring at 62-63). Saves 3-9% of pay in
# all; balance 80-95% of the age multiple, retirement spending 72-78% of salary, so the other
# four causes stay healthy. The screen projection runs out by 90, and raising saving to 15%
# fixes it. The age and retirement-age draws are weighted because the depletion selector
# rejects older and later-retiring savers more; accepted draws come out close to uniform
# over ages 30-50 and retirement ages 64-67.
# Saving is drawn as one total (_sr, employer match and HSA included) and split realistically:
# a full HSA only when it is at most half the saving, the employer match from a real formula
# (100% up to 3% or 4% of pay, or 50% up to 6%), so the match never exceeds the employee's own
# deferral, and deferrals capped at the IRS limits in 2026 and in the retirement year (the
# catch-up is 11,250 at 60-63 and 8,000 from 64; Roth when 2025 wages exceed 150,000).
code: LS
cell: WS
persona: working_single
p1:
  helpers:
    _band: {choice: [0, 1, 2, 3], weights: [0.10, 0.12, 0.19, 0.59]}   # ages 30-34, 35-39, 40-44, 45-50
    _u: {uniform: [0.0, 1.0]}
    _age: {expr: "min(50, 30 + 5 * _band + floor(_u * (6 if _band == 3 else 5)))"}
    _ret_age: {choice: [64, 65, 66, 67], weights: [0.09, 0.13, 0.30, 0.48]}
    _ss_off: {uniform: [0.0, 0.9]}              # claims 0.0-0.9 years after the first retired age, never before 66 (bridge_years <= 1)
    _career: {uniform: [0.78, 0.95]}           # career-average earnings against today's pay
    _aime: {expr: "min(salary * _career / 12, 15375)"}
    _pia: {expr: "12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))"}
    _spend: {uniform: [0.72, 0.78]}             # total retirement spending / salary (ES line 0.80)
    _sr: {uniform: [0.03, 0.09]}                # total saving / salary, match and HSA included (LS line 0.15)
    _bal: {uniform: [0.80, 0.95]}               # balance against the age multiple (LB line 0.75)
    _tax_sh: {uniform: [0.05, 0.15]}
    _roth_sh: {uniform: [0.0, 0.06]}
    _hsa_on: {choice: [0, 1]}
    _hsa_bal: {uniform: [2000, 15000]}
    _formula: {choice: [0, 1, 2]}                # employer match: 100% up to 3%, 100% up to 4%, or 50% up to 6% of pay
    _mrate: {expr: "1.0 if _formula < 2 else 0.5"}
    _mlim: {expr: "0.03 if _formula == 0 else (0.04 if _formula == 1 else 0.06)"}
    _hsa_r: {expr: "hsa_limit() / salary if (_hsa_on == 1 and hsa_limit() <= 0.5 * _sr * salary) else 0.0"}   # a full HSA only when it is at most half the saving
    _r: {expr: "_sr - _hsa_r"}                   # employee deferral + match, as a share of pay
    _d: {expr: "_r / (1 + _mrate) if _r / (1 + _mrate) <= _mlim else _r - _mrate * _mlim"}   # employee deferral rate; the match never exceeds it
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {fixed: null}
    ss_age: {expr: "max(66.0, _ret_age + 1 + _ss_off)"}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: single}
    target_asset_mix: {uniform_int: [3, 5]}
    salary: {uniform: [60000, 150000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {fixed: 0}
    ss_income: {expr: "_pia * claim_factor(ss_age)"}
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [7000, 11000]}
    balance_pre: {expr: "_bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "min(_d * salary, pretax_limit(2026), pretax_limit(retirement_year))"}
    balance_roth: {expr: "_roth_sh * _bal * multiple_target(_age) * salary"}
    contribution_roth: {expr: "_d * salary - contribution_pre"}   # only the part the pre-tax limit (or the Roth catch-up rule) will not take
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false]}          # equal odds (global default 0.8/0.2) keeps income_floor_gap under 30% in P2
    profit_share_percent: {fixed: 0}
    match_percent: {expr: "_r - _d"}
    balance_hsa: {expr: "_hsa_on * _hsa_bal"}
    contribution_hsa: {expr: "_hsa_r * salary"}
    balance_taxable: {expr: "_tax_sh * _bal * multiple_target(_age) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "savings_rate() < 0.15"
    - "balance_ratio() >= 0.80"
    - "spending_ratio() <= 0.78"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 133000"
    - "median_depletion_year() <= birth_year + 90"
  opportunities:
    - scenario: low_savings_rate
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [7000, 14000]
      note: to a 15% savings rate, employer money included
# LS-2-WS  low_savings_rate, working single, P2 marginal.
# As LS-1-WS, but saving sits just under the line (12-14.5% of pay) and the shortfall is
# borderline (the screen projection runs out by 95): the 15% fix adds only 0.5-3% of pay, so
# it halves the shortfall in about half the draws. Retirement is 64-65: at this saving a
# household retiring at 66-67 lasts (about 1% of such draws run short on the screen).
p2:
  set:
    _band: {choice: [0, 1, 2, 3], weights: [0.17, 0.19, 0.22, 0.42]}   # ages 30-34, 35-39, 40-44, 45-50
    _ret_age: {choice: [64, 65], weights: [0.15, 0.85]}   # weighted so accepted draws split about 40/60
    _sr: {uniform: [0.12, 0.145]}               # total saving / salary, match and HSA included (LS line 0.15)
  constraints:
    - "savings_rate() < 0.15"
    - "balance_ratio() >= 0.80"
    - "spending_ratio() <= 0.78"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 133000"
    - "median_depletion_year() <= birth_year + 95"
  outcome_marginal: false
  opportunities:
    - scenario: low_savings_rate
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [1000, 4000]
      note: to a 15% savings rate, employer money included
# LS-3-WS  low_savings_rate, working single, P3 near miss.
# As LS-1-WS, but saving is 16.5-19.5% of pay (10-30% past the 15% line) and there is no
# depletion selector, so ages and retirement ages are drawn uniformly over the cell: the
# household mostly lasts, and low saving cannot be the cause. (With LS-1's selector added,
# almost no draws pass, which is the evidence that saving drives the LS-1 shortfalls.)
p3:
  set:
    _age: {uniform_int: [30, 50]}
    _ret_age: {uniform_int: [64, 67]}
    _sr: {uniform: [0.165, 0.195]}              # total saving / salary, match and HSA included (LS line 0.15)
  constraints:
    - "savings_rate() >= 0.165"
    - "balance_ratio() >= 0.80"
    - "spending_ratio() <= 0.78"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 133000"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### LS WM

```yaml
# LS-1-WM  low_savings_rate, working couple (both earn), P1 textbook.
# Age 32-50, household salary 100k-250k (MAGI under the 222,000 avoid line caps a low saver
# near 235k), spouse share 0.3-0.5, retires at 64-67 and claims the year after. Saves 3-9%
# of pay in all; balance 80-90% of the age multiple, spending 72-78% of salary. The screen
# projection runs out by 90. Age and retirement-age draws are weighted against the
# selector; couples aged 46-50 still mostly qualify only when they retire at 64-65.
# Saving is drawn as one total (_sr, employer match and HSA included) and split realistically:
# a full HSA only when it is at most half the saving, the employer match from a real formula
# (100% up to 3% or 4% of pay, or 50% up to 6%), so the match never exceeds the employee's own
# deferral, and deferrals capped at the IRS limits in 2026 and in the retirement year (the
# catch-up is 11,250 at 60-63 and 8,000 from 64; Roth when 2025 wages exceed 150,000).
code: LS
cell: WM
persona: working_couple
p1:
  helpers:
    _band: {choice: [0, 1, 2, 3], weights: [0.13, 0.19, 0.30, 0.38]}   # ages 32-35, 36-40, 41-45, 46-50
    _u: {uniform: [0.0, 1.0]}
    _age: {expr: "32 + floor(_u * 4) if _band == 0 else 31 + 5 * _band + floor(_u * 5)"}
    _spouse_gap: {uniform_int: [0, 2]}         # spouse 0-2 years younger: the spouse's slice of benefits starts at most 3 years after retirement
    _ret_age: {choice: [64, 65, 66, 67], weights: [0.14, 0.20, 0.30, 0.36]}
    _ss_off: {uniform: [0.0, 0.9]}              # claims 0.0-0.9 years after the first retired age, never before 66 (bridge_years <= 1)
    _career: {uniform: [0.78, 0.95]}           # career-average earnings against today's pay
    _aime1: {expr: "min(salary * (1 - spouse_salary_share) * _career / 12, 15375)"}
    _aime2: {expr: "min(salary * spouse_salary_share * _career / 12, 15375)"}
    _pia1: {expr: "12 * (0.9 * min(_aime1, 1286) + 0.32 * max(0, min(_aime1, 7749) - 1286) + 0.15 * max(0, _aime1 - 7749))"}
    _pia2: {expr: "12 * (0.9 * min(_aime2, 1286) + 0.32 * max(0, min(_aime2, 7749) - 1286) + 0.15 * max(0, _aime2 - 7749))"}
    _spf: {expr: "1 - max(0, 67 - ss_age) * 12 * 25 / 3600"}  # spousal top-up factor: reduced 25/36% a month before 67, no delayed credits
    _spend: {uniform: [0.72, 0.78]}             # total retirement spending / salary (ES line 0.80)
    _sr: {uniform: [0.03, 0.09]}                # total saving / salary, match and HSA included (LS line 0.15)
    _bal: {uniform: [0.80, 0.90]}               # balance against the age multiple (LB line 0.75)
    _tax_sh: {uniform: [0.05, 0.15]}
    _roth_sh: {uniform: [0.0, 0.06]}
    _hsa_on: {choice: [0, 1]}
    _hsa_bal: {uniform: [3000, 20000]}
    _formula: {choice: [0, 1, 2]}                # employer match: 100% up to 3%, 100% up to 4%, or 50% up to 6% of pay
    _mrate: {expr: "1.0 if _formula < 2 else 0.5"}
    _mlim: {expr: "0.03 if _formula == 0 else (0.04 if _formula == 1 else 0.06)"}
    _hsa_r: {expr: "hsa_limit() / salary if (_hsa_on == 1 and hsa_limit() <= 0.5 * _sr * salary) else 0.0"}   # a full HSA only when it is at most half the saving
    _r: {expr: "_sr - _hsa_r"}                   # employee deferral + match, as a share of pay
    _d: {expr: "_r / (1 + _mrate) if _r / (1 + _mrate) <= _mlim else _r - _mrate * _mlim"}   # employee deferral rate; the match never exceeds it
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {expr: "birth_year + _spouse_gap"}
    ss_age: {expr: "max(66.0, _ret_age + 1 + _ss_off)"}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: married}
    target_asset_mix: {uniform_int: [3, 5]}
    salary: {uniform: [100000, 250000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {uniform: [0.3, 0.5]}
    ss_income: {expr: "(_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2) * _spf"}  # own benefits at the claim factor, plus the spousal top-up (no delayed credits on it)
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [12000, 20000]}
    balance_pre: {expr: "_bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "min(_d * salary, pretax_limit(2026), pretax_limit(retirement_year))"}
    balance_roth: {expr: "_roth_sh * _bal * multiple_target(_age) * salary"}
    contribution_roth: {expr: "_d * salary - contribution_pre"}   # only the part the pre-tax limit (or the Roth catch-up rule) will not take
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false]}          # equal odds (global default 0.8/0.2) keeps income_floor_gap under 30% in P2
    profit_share_percent: {fixed: 0}
    match_percent: {expr: "_r - _d"}
    balance_hsa: {expr: "_hsa_on * _hsa_bal"}
    contribution_hsa: {expr: "_hsa_r * salary"}
    balance_taxable: {expr: "_tax_sh * _bal * multiple_target(_age) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "savings_rate() < 0.15"
    - "balance_ratio() >= 0.80"
    - "spending_ratio() <= 0.78"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 222000"
    - "median_depletion_year() <= birth_year + 90"
  opportunities:
    - scenario: low_savings_rate
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [12000, 23000]
      note: to a 15% savings rate, employer money included
# LS-2-WM  low_savings_rate, working couple, P2 marginal.
# As LS-1-WM, but saving sits just under the line (12-14.5% of pay), the shortfall is
# borderline (screen projection runs out by 95), and retirement is 64-65 (at this saving a
# couple retiring at 66 or later lasts).
p2:
  set:
    _band: {choice: [0, 1, 2, 3], weights: [0.22, 0.22, 0.26, 0.30]}   # ages 32-35, 36-40, 41-45, 46-50
    _ret_age: {choice: [64, 65], weights: [0.20, 0.80]}   # weighted so accepted draws split about 55/45
    _sr: {uniform: [0.12, 0.145]}               # total saving / salary, match and HSA included (LS line 0.15)
  constraints:
    - "savings_rate() < 0.15"
    - "balance_ratio() >= 0.80"
    - "spending_ratio() <= 0.78"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 222000"
    - "median_depletion_year() <= birth_year + 95"
  outcome_marginal: false
  opportunities:
    - scenario: low_savings_rate
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [2000, 6000]
      note: to a 15% savings rate, employer money included
# LS-3-WM  low_savings_rate, working couple, P3 near miss.
# As LS-1-WM, but saving is 16.5-19.5% of pay and there is no depletion selector (ages and
# retirement ages uniform over the cell).
p3:
  set:
    _age: {uniform_int: [32, 50]}
    _ret_age: {uniform_int: [64, 67]}
    _sr: {uniform: [0.165, 0.195]}              # total saving / salary, match and HSA included (LS line 0.15)
  constraints:
    - "savings_rate() >= 0.165"
    - "balance_ratio() >= 0.80"
    - "spending_ratio() <= 0.78"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 222000"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### LS PS

```yaml
# LS-1-PS  low_savings_rate (primary) + low_balance (secondary, present), pre-retiree single,
# P1 textbook, TWO-CAUSE.
# Household: single, 60-63 in 2026, salary 70k-140k, saves 2-5% of pay in all (employee
# deferral plus an employer match no larger than it, HSA included) and holds only 55-72% of the
# age multiple (8x at 60 to about 8.9x at 63), so about 4.5-6.4x salary. A household that saves
# 2-5% now realistically saved little for years, so the low balance is part of the same story.
# Retirement spending 68-76% of salary (health included); Social Security from a bend-point PIA
# on 80-95% career earnings, claimed 0.5-1.9 years after the first retired age (never before 66).
# Key dials: _sr (LS: savings_rate() < 0.15) and _bal (LB: balance_ratio() <= 0.72 < 0.75).
# Narrowing, stated: ages 60-63 (bridge_years() <= 1 with ss_age >= 66 forces retirement at
# 64+, so 55-58 cannot work only to 2031; age 59 retires at 64, claims at 66 and runs out before
# the window in nearly every draw). Ages 60-62 work six years (to 2031, retiring at 65-67), 63
# works five (to 2030, at 67). Salary 70k-140k of the cell's 70k-180k: the 133,000 MAGI avoid
# line caps a low saver there. Roth share 0-2% of the balance (keeps bracket_usage quiet).
# Selector: the screen projection must run out between age 89 and 94, shifted by
# (salary - 100,000) / 20,000 years (the lite checker's median path runs out about 1 year later
# than the screen at 70k-85k, about when it does at 85k-100k, and 1-3 years earlier above 100k;
# the gap also grows with age). On the checker the median path then runs out at about 88-92
# (median 90). Without it only about a third of draws carry LS and 42-46% LB, and about 27% run
# short with no cause test firing (depletion at 80-86, too early for any one fix to halve).
# Expected co-fires: low_balance (secondary, present; LB's "save 5% more or work 2 more years"
# halves the shortfall, almost always through the two extra years), median_shortfall and
# shortfall_risk (success about 0.25-0.41), tax_torpedo (ride-along, about 75%), rmd_pressure
# about 10-20% (leave to the checker). ES, UB and UE are structurally quiet: spending_ratio()
# <= 0.76 and savings_need_ratio() <= 0.42, bridge_years() <= 1, retirement at 64+.
# LIMITATION: both fixes act on the same short, late window. With at most six working years the
# 15% fix adds about 0.5-0.8 salary-years, and among LS & LB hits a 5% spending cut, or topping
# the balance up to 0.80 of the multiple, also halves the shortfall in every record measured
# (240 draws; a top-up only to the 0.75 LB line does in about 90%). The
# selector, not the saving dial alone, picks the shortfall; low saving is credited jointly with
# the low balance, not as the only cause. The same household at 16.5-19.5% saving (LS-3-PS)
# passes the same window about as often.
code: LS
cell: PS
persona: pre_retiree_single
secondary:
  - {id: low_balance, role: secondary, expected: present}
p1:
  helpers:
    _age: {uniform_int: [60, 63]}
    _yl: {fixed: 5}                               # works through 2031 (63: through 2030, the 67 cap)
    _ret_age: {expr: "min(67, max(64, _age + _yl))"}
    _ss_off: {uniform: [0.5, 1.9]}              # claims 0.5-1.9 years after the first retired age, never before 66 (bridge_years <= 1)
    _career: {uniform: [0.80, 0.95]}           # career-average earnings against today's pay
    _aime: {expr: "min(salary * _career / 12, 15375)"}
    _pia: {expr: "12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))"}
    _spend: {uniform: [0.68, 0.76]}             # total retirement spending / salary (ES line 0.80)
    _sr: {uniform: [0.02, 0.05]}              # total saving / salary, match and HSA included (LS line 0.15)
    _bal: {uniform: [0.55, 0.72]}               # balance against the age multiple (LB line 0.75)
    _tax_sh: {uniform: [0.05, 0.15]}
    _roth_sh: {uniform: [0.0, 0.02]}            # small Roth share keeps bracket_usage quiet
    _hsa_on: {choice: [0, 1]}
    _hsa_bal: {uniform: [2000, 15000]}
    _formula: {choice: [0, 1, 2]}                # employer match: 100% up to 3%, 100% up to 4%, or 50% up to 6% of pay
    _mrate: {expr: "1.0 if _formula < 2 else 0.5"}
    _mlim: {expr: "0.03 if _formula == 0 else (0.04 if _formula == 1 else 0.06)"}
    _hsa_r: {expr: "hsa_limit() / salary if (_hsa_on == 1 and hsa_limit() <= 0.5 * _sr * salary) else 0.0"}   # a full HSA only when it is at most half the saving
    _r: {expr: "_sr - _hsa_r"}                   # employee deferral + match, as a share of pay
    _d: {expr: "_r / (1 + _mrate) if _r / (1 + _mrate) <= _mlim else _r - _mrate * _mlim"}   # employee deferral rate; the match never exceeds it
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {fixed: null}
    ss_age: {expr: "max(66.0, _ret_age + 1 + _ss_off)"}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: single}
    target_asset_mix: {uniform_int: [3, 5]}
    salary: {uniform: [70000, 140000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {fixed: 0}
    ss_income: {expr: "_pia * claim_factor(ss_age)"}
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [7000, 12000]}
    balance_pre: {expr: "_bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "min(_d * salary, pretax_limit(2026), pretax_limit(retirement_year))"}
    balance_roth: {expr: "_roth_sh * _bal * multiple_target(_age) * salary"}
    contribution_roth: {expr: "_d * salary - contribution_pre"}   # only the part the pre-tax limit (or the Roth catch-up rule) will not take
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false]}          # equal odds
    profit_share_percent: {fixed: 0}
    match_percent: {expr: "_r - _d"}
    balance_hsa: {expr: "_hsa_on * _hsa_bal"}
    contribution_hsa: {expr: "_hsa_r * salary"}
    balance_taxable: {expr: "_tax_sh * _bal * multiple_target(_age) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "savings_rate() < 0.15"
    - "balance_ratio() <= 0.72"
    - "spending_ratio() <= 0.76"
    - "savings_need_ratio() <= 0.42"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 133000"
    - "median_depletion_year() - birth_year >= 89 + (salary - 100000) / 20000 and median_depletion_year() - birth_year <= 94 + (salary - 100000) / 20000"
  opportunities:
    - scenario: low_savings_rate
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [9000, 14000]
      note: to a 15% savings rate, employer money included
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years}
  interactions:
    - {a: low_savings_rate, b: low_balance, type: reinforcing}
# LS-2-PS  low_savings_rate (primary, marginal) + low_balance (secondary, present), pre-retiree
# single, P2 marginal on the LS dial, TWO-CAUSE.
# As LS-1-PS (same household, balance 55-72% of the age multiple, spending 68-76% of salary,
# ages 60-63, salary 70k-140k, same selector), but total saving is 6.5-9% of pay. In this band
# the 15% fix (6-8.5 points more for five or six years) halves the median-path shortfall about
# half the time; below 6.5% it nearly always does, above 10% rarely (the earlier isolated round
# found the same 6.5-9% band; the lower balance did not move it, because the selector holds the
# shortfall size about fixed). The saving line itself is not marginal: the marginality is in
# the fix-halving clause.
# Narrowing, stated: as LS-1-PS (ages 60-63; salary 70k-140k under the 133,000 MAGI line; Roth
# share 0-2%).
# Selector: as LS-1-PS (screen runs out at 89-94 + (salary - 100,000) / 20,000); on the checker
# the median path runs out at about 88-92.
# Expected co-fires: low_balance present in nearly every record (save 5% more or work 2 more
# years halves it), median_shortfall, shortfall_risk, tax_torpedo (ride-along), rmd_pressure
# about 10-20% (leave to the checker). ES, UB and UE structurally quiet as in LS-1-PS.
# LIMITATION: both fixes act on the same short, late window; a 5% spending cut or a balance
# top-up to 0.80 of the multiple halves these shortfalls about as often as in LS-1-PS, so the
# label credits low saving jointly with the low balance. Within this band, whether LS fires
# depends more on where the checker's depletion age lands (0% at 88, about 50% at 90, 100% at
# 92+) and on salary (about 80% at 70k-100k, under 20% above 125k) than on the saving rate
# (about 67% at 6.5-7% to 42% at 8.5-9%). The slot is marginal as a whole; each record's label
# still follows the checker.
p2:
  set:
    _sr: {uniform: [0.065, 0.09]}              # marginal band: the 15% fix halves the shortfall about half the time here
  outcome_marginal: false
  opportunities:
    - scenario: low_savings_rate
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [6000, 9000]
      note: to a 15% savings rate, employer money included
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years}
# LS-3-PS  low_savings_rate near miss (absent) + low_balance (present), pre-retiree single, P3.
# As LS-1-PS (same household, balance 55-72% of the age multiple, spending 68-76% of salary,
# ages 60-63, salary 70k-140k), but total saving is 16.5-19.5% of pay, 10-30% past the 0.15
# line, so LS cannot fire (structural). Expected label: low_savings_rate absent, low_balance
# present (the balance is still under 75% of the multiple, and saving 5% more or working 2 more
# years halves the shortfall).
# Narrowing, stated: as LS-1-PS (ages 60-63; salary 70k-140k, kept equal to P1 although the
# MAGI line no longer binds at this saving; Roth share 0-2%).
# Selector: KEPT from LS-1-PS (screen runs out at 89-94 + (salary - 100,000) / 20,000; on the
# checker the median path runs out at about 88-92). Without it only about 58% of these draws
# have a median shortfall and about 50% carry LB, leaving some shortfalls with no cause test;
# with it LB fires in nearly every record.
# Expected co-fires: low_balance (present), median_shortfall, shortfall_risk, tax_torpedo
# (ride-along), rmd_pressure about 10% (leave to the checker). ES, UB and UE structurally quiet.
# LIMITATION: the selector forces a late shortfall on a household that saves well, so the
# depletion window, with the low balance, makes the shortfall; LS-1-PS households pass the same
# window about as often, which is why LS-1-PS credits low saving jointly with the low balance.
p3:
  set:
    _sr: {uniform: [0.165, 0.195]}              # near miss: 10-30% past the 0.15 LS line, so LS cannot fire
  constraints:
    - "savings_rate() >= 0.165"
    - "balance_ratio() <= 0.72"
    - "spending_ratio() <= 0.76"
    - "savings_need_ratio() <= 0.42"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 133000"
    - "median_depletion_year() - birth_year >= 89 + (salary - 100000) / 20000 and median_depletion_year() - birth_year <= 94 + (salary - 100000) / 20000"
  secondary:
    - {id: low_balance, role: secondary, expected: present}
    - {id: median_shortfall, role: secondary, expected: present}
```

### LS PM

```yaml
# LS-1-PM  low_savings_rate (primary) + low_balance (secondary), pre-retiree couple, P1 textbook.
# Two-cause cell: low saving today AND a balance under 75% of the age multiple. A pre-retiree
# saving 2-5% realistically saved little for years, so the balance is low too.
# Expected label: low_savings_rate primary present; low_balance secondary present;
# elevated_spending, underfunded_bridge, underfunded_early_retirement absent.
# Key dial: total saving 2-5% of pay (LS line 15%).
# Expected co-fires (leave to the checker): median_shortfall and shortfall_risk (success about
# 0.3-0.45) in nearly every draw; tax_torpedo in about half; rmd_pressure in a few percent.
# Measured (mccheck_lite, 80 draws x 3 seeds at this path): constraint pass 28% (27-30%); LS 96%,
# LB 98%, LS and LB together 96%; ES, UB, UE 0%. Accepted draws: saving 2-5%, balance 0.61-0.71,
# spending 0.62-0.74 of salary, need 0.26-0.33, checker depletion at 87-94 (1-3% last to 95);
# one-earner couples 25% of accepted draws.
# Attribution among LS&LB hits (n=231): the 15% fix alone halves 100%, a balance raised to 0.80 of
# the multiple (nothing else changed) halves 100%, a 5% spending cut halves 100% (median remaining
# shortfall 0 for all three); two more working years 100%, +5% saving 41% (LB fires mostly via
# work+2); raising saving to 18% removes the median shortfall entirely in 94%.
# Household: primary aged 59-62 in 2026, works through 2031 (retires at 64-67 with six more years
# of wages), spouse 0-2 years younger. Household salary 120k-235k, spouse_salary_share exactly 0
# (one earner, the spouse takes a spousal benefit) in 30% of draws, else 0.15-0.5; health 12k-20k.
# Social Security: bend-point PIA per earner on 80-95% of today's pay; own benefits take the
# claim factor (delayed credits), the spousal top-up max(0, 0.5*PIA1 - PIA2) takes the spousal
# reduction before 67 (25/36% a month) and no credits. Both claim at ss_age, 0.5-1.9 years after
# the primary's first retired age and never before 66, so bridge_years() <= 1.
# Narrowing: ages 59-62, not 55-63. Ages 55-58 are forced out: bridge_years() <= 1 with
# ss_age >= 66 needs retirement at 64+, which they cannot reach by 2031. Every draw works through
# 2031 (retirement_year 2031, the most wages the cell allows, which the 15% fix needs), and the
# last working age is capped at 67, so age 63 is left out by choice (it would retire at 68).
# Salary 120k-235k, not 300k, because magi_2026() <= 222000 (Roth phase-out avoid line) caps a
# low saver there (a 2-5% saver reaches about 224k, the P2 and P3 savers about 235k).
# Balance (second cause): 60-72% of the age multiple (7.8x at 59 to 8.6x at 62; LB line 75%), split
# 5-15% taxable, 0-2% Roth (keeps bracket_usage quiet), HSA 3k-20k when used, rest pre-tax.
# Spending: Social Security plus a savings need equal to a 5.0-6.5% draw on today's balance
# (helper _w), so the need tracks the balance and the depletion selector keeps about a quarter
# of draws; spending_ratio() <= 0.76 and savings_need_ratio() <= 0.42 keep ES clearly quiet.
# Selector: median_depletion_year() at birth_year + 90..94 (the screen projection runs out at
# 90-94), so the median-path shortfall is a few late years that both fixes can halve. The checker
# puts depletion at about 87-94; a few percent of accepted draws last to 95 in the checker.
# Saving is drawn as one total (_sr, employer match and HSA included) and split realistically: a
# full HSA only when it is at most half the saving, the employer match from a real formula (100%
# up to 3% or 4% of pay, or 50% up to 6%), so the match never exceeds the employee's own deferral,
# and deferrals capped at min(pretax_limit(2026), pretax_limit(retirement_year)) with any excess in
# contribution_roth (catch-up 11,250 at 60-63, 8,000 from 64; Roth catch-up above 150k of 2025
# wages); total deferral within min(household_deferral_limit(2026), household_deferral_limit(retirement_year)).
# annuity_ok {choice: [true, false]} with equal odds; valley_years() <= 2; retirement_age() >= 55.
# LIMITATION: both fixes act on the same short window. With at most six working years the 15%
# fix adds roughly 0.5-0.8 salary-years; +5% saving, two more working years, a balance top-up and
# a 5% spending cut are levers of similar or larger size, and the shortfall is only a few late
# years, so nearly every lever of about one salary-year halves it. The depletion selector, the
# need-tracks-balance construction and the 2.6% screen return are what put the shortfall there.
# P8 is derived from this file by blanking contribution_pre.
code: LS
cell: PM
persona: pre_retiree
secondary:
  - {id: low_balance, role: secondary, expected: present}
p1:
  helpers:
    _age: {uniform_int: [59, 62]}
    _yl: {fixed: 5}                               # works through 2031: six more years of wages, the most the cell allows
    _spouse_gap: {uniform_int: [0, 2]}         # spouse 0-2 years younger
    _ret_age: {expr: "min(67, max(64, _age + _yl))"}
    _ss_off: {uniform: [0.5, 1.9]}              # claims 0.5-1.9 years after the first retired age, never before 66 (bridge_years <= 1)
    _career: {uniform: [0.80, 0.95]}           # career-average earnings against today's pay
    _aime1: {expr: "min(salary * (1 - spouse_salary_share) * _career / 12, 15375)"}
    _aime2: {expr: "min(salary * spouse_salary_share * _career / 12, 15375)"}
    _pia1: {expr: "12 * (0.9 * min(_aime1, 1286) + 0.32 * max(0, min(_aime1, 7749) - 1286) + 0.15 * max(0, _aime1 - 7749))"}
    _pia2: {expr: "12 * (0.9 * min(_aime2, 1286) + 0.32 * max(0, min(_aime2, 7749) - 1286) + 0.15 * max(0, _aime2 - 7749))"}
    _spm: {expr: "max(0, (67 - ss_age) * 12)"}   # months the spouse claims before 67 (both claim at ss_age, each in their own year)
    _spf: {expr: "1.0 if ss_age >= 67 else 1 - (25 / 3600) * min(36, _spm) - (5 / 1200) * max(0, _spm - 36)"}   # spousal reduction; the top-up earns no delayed credits
    _one: {choice: [1, 0], weights: [0.3, 0.7]}   # one-earner couple in 30% of draws
    _sh: {uniform: [0.15, 0.5]}
    _w: {uniform: [0.05, 0.065]}               # the savings need (spending above Social Security) as a draw on today's balance
    _spend: {expr: "ss_income / salary + _w * _bal * multiple_target(_age)"}   # total retirement spending / salary (ES line 0.80)
    _sr: {uniform: [0.02, 0.05]}                # total saving / salary, match and HSA included (LS line 0.15)
    _bal: {uniform: [0.6, 0.72]}               # balance against the age multiple (LB line 0.75)
    _tax_sh: {uniform: [0.05, 0.15]}
    _roth_sh: {uniform: [0.0, 0.02]}
    _hsa_on: {choice: [0, 1]}
    _hsa_bal: {uniform: [3000, 20000]}
    _formula: {choice: [0, 1, 2]}                # employer match: 100% up to 3%, 100% up to 4%, or 50% up to 6% of pay
    _mrate: {expr: "1.0 if _formula < 2 else 0.5"}
    _mlim: {expr: "0.03 if _formula == 0 else (0.04 if _formula == 1 else 0.06)"}
    _hsa_r: {expr: "hsa_limit() / salary if (_hsa_on == 1 and hsa_limit() <= 0.5 * _sr * salary) else 0.0"}   # a full HSA only when it is at most half the saving
    _r: {expr: "_sr - _hsa_r"}                   # employee deferral + match, as a share of pay
    _d: {expr: "_r / (1 + _mrate) if _r / (1 + _mrate) <= _mlim else _r - _mrate * _mlim"}   # employee deferral rate; the match never exceeds it
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {expr: "birth_year + _spouse_gap"}
    ss_age: {expr: "max(66.0, _ret_age + 1 + _ss_off)"}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: married}
    target_asset_mix: {uniform_int: [3, 5]}
    salary: {uniform: [120000, 235000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {expr: "0.0 if _one == 1 else _sh"}   # one earner (exactly 0) or 0.15-0.5
    ss_income: {expr: "(_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2) * _spf"}   # own benefits with delayed credits; spousal top-up without
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [12000, 20000]}
    balance_pre: {expr: "_bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "min(_d * salary, pretax_limit(2026), pretax_limit(retirement_year))"}
    balance_roth: {expr: "_roth_sh * _bal * multiple_target(_age) * salary"}
    contribution_roth: {expr: "_d * salary - contribution_pre"}   # only the part the pre-tax limit (or the Roth catch-up rule) will not take
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false]}          # equal odds
    profit_share_percent: {fixed: 0}
    match_percent: {expr: "_r - _d"}
    balance_hsa: {expr: "_hsa_on * _hsa_bal"}
    contribution_hsa: {expr: "_hsa_r * salary"}
    balance_taxable: {expr: "_tax_sh * _bal * multiple_target(_age) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "savings_rate() < 0.15"
    - "balance_ratio() < 0.75"
    - "spending_ratio() <= 0.76"
    - "savings_need_ratio() <= 0.42"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 222000"
    - "median_depletion_year() >= birth_year + 90 and median_depletion_year() <= birth_year + 94"
  opportunities:
    - scenario: low_savings_rate
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [15000, 25000]
      note: to a 15% savings rate, employer money included
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years}
  interactions:
    - {a: low_savings_rate, b: low_balance, type: reinforcing}
# LS-2-PM  low_savings_rate (primary, marginal) + low_balance (secondary), pre-retiree couple, P2.
# As LS-1-PM, but total saving is 7.5-10.5% of pay: the band where the 15% fix halves the
# median-path shortfall about half the time. With the balance at 60-72% of the multiple the band
# sits higher than the isolated round's 6.5-9% (here 6-7% fires ~75-85%, 9-10% ~45%, 11-12% ~20%,
# 13%+ under 5%). The LB fix (+5% saving or two more working years) still halves the shortfall in
# nearly every draw, so low_balance stays clearly present.
# Expected label: low_savings_rate primary, marginal (difficulty 2); low_balance secondary
# present; ES, UB, UE absent. Co-fires as LS-1-PM (median_shortfall, shortfall_risk, tax_torpedo).
# Measured (mccheck_lite, 80 draws x 3 seeds at this path): constraint pass 35% (30-38%); LS 54%
# (50/54/56% by seed), LB 96%, LS and LB together 54%; ES, UB, UE 0%. Checker depletion 87-94.
# Within this band, whether LS fires depends more on where the checker's depletion age lands
# (0-3% at 88-89, about 40% at 90, 65% at 91, 100% at 92-94) than on the saving rate (about 70%
# at the bottom of the band to 33% at the top). The slot is marginal as a whole; each record's
# label still follows the checker.
p2:
  set:
    _sr: {uniform: [0.075, 0.105]}                # total saving / salary, match and HSA included (LS line 0.15)
  outcome_marginal: false
  opportunities:
    - scenario: low_savings_rate
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [8000, 14000]
      note: to a 15% savings rate, employer money included
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years}
# LS-3-PM  low_savings_rate near miss on the saving dial, pre-retiree couple, P3.
# As LS-1-PM (same household, same 60-72% balance band, same need draw), but total saving is
# 16.5-19.5% of pay, 10-30% past the 15% line, so low_savings_rate is structurally absent.
# Expected label: low_savings_rate absent (near miss); low_balance present (the label carries
# it); ES, UB, UE absent. The P1-style depletion window is KEPT: without it only about half of
# these households run out on the median path and LB fires in about 50%; with it LB fires in
# nearly every draw. The window selects the higher-need end of the same _w range because the
# extra saving pushes depletion later, so P3 households spend a little more of their pay than
# P1's. Co-fires: median_shortfall, shortfall_risk, tax_torpedo as LS-1-PM; income_floor_gap
# about 4% (left to the checker).
# Measured (mccheck_lite, 80 draws x 3 seeds at this path): constraint pass 22% (20-27%); LS 0%;
# LB 94% (92/94/100% by seed); ES, UB, UE 0%. Accepted draws: saving 17-19%, balance 0.61-0.71,
# spending 0.64-0.75, need 0.29-0.35; _w 5.8-6.4% (P1: 5.1-5.9%); primary age 59 in about half.
p3:
  set:
    _sr: {uniform: [0.165, 0.195]}                # total saving / salary, match and HSA included (LS line 0.15)
  constraints:
    - "savings_rate() >= 0.165"
    - "balance_ratio() < 0.75"
    - "spending_ratio() <= 0.76"
    - "savings_need_ratio() <= 0.42"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 222000"
    - "median_depletion_year() >= birth_year + 90 and median_depletion_year() <= birth_year + 94"
  secondary:
    - {id: low_balance, role: secondary, expected: present}
    - {id: median_shortfall, role: secondary, expected: present}
```

## ES: elevated_spending

The household plans to spend more than 80% of salary in retirement, and more than 45% of salary has to come from savings. On the median path it runs out, and cutting spending to the line halves the shortfall.

**Construction.** Saving and balance are clearly healthy: saving 17% to 20.5% and balance 0.95 to 1.15 of the multiple. Spending is the dial:

- **P1:** 93% to 100% of salary with `savings_need_ratio()` of at least 0.55. Spending is never above gross pay.
- **P2:** 0.5% to 12% over the binding line, max(80% of salary, Social Security + 45% of salary). Dialing against that line keeps the P2 salary spread the same as P1's. A raw spending band with a need floor filters out low salaries instead.
- **P3:** 60% to 72% of salary.

ES records run out late: about 79 to 88 in the pre-retiree P1 cells (median 82 to 83), 80 to 92 in the working P1 cells and 84 to 93 in P2, so the spending cut removes most or all of the shortfall. Saving 5% more or working two more years also halves it in many hits: 74% to 75% in the working P1 cells, 48% to 49% in the pre-retiree P1 cells (where saving 5% more halves almost none), and 96% to 100% of P2 hits (share of ES hits, light checker, 80 draws x seeds 1-3, mccheck_lite 2).

**Retirement age drives the rate.** Retiring at 62 to 64 fires at about 100%, and retiring at 67 at 20% to 55%. In P2 the marginal spread comes mostly through retirement age. Claiming at 65.25 or later after retiring at 62 keeps the bridge at 2 years or less, so UB and `ss_bridge` stay quiet.

**Pre-retiree cells (PS, PM).** Ages 57 to 63. Ages 55 to 56 would have to retire at 60 to 61 by 2031, which needs a bridge of 3+ years (UB's line) or a claim at 62 (`ss_bridge`). Households retiring at 62 to 63 still run short at the spending line unless the balance is further ahead. Adding 6% of the multiple per year of retiring before 65 makes a plan at the line funded, so the cut really fixes it. High earners defer more pre-tax so 2026 MAGI stays under the loosened ES cap ($140,000 single, $225,000 married). That lets single salaries reach about $165k and couples about $285k.

**Healthcare cells (PS-H, PM-H).** Health costs are $21k to $32k a year single and $36k to $52k married. A constraint requires that ordinary health costs (about $9k single, $16k married) would leave the household under one of the lines, so health is what carries spending over. Health has to be a large share of pay, so these cells skew to lower salaries; P1 and P8 pass about 28% to 42% of draws and P2 and P3 about 65% to 82%. The higher the health share, the more often working two more years also halves the shortfall: 79% of single hits and 83% of married (measure alternatives, P1, 80 draws x 3 seeds, mccheck_lite 2). The opportunity is the same spending cut. Health costs are hard to cut, so the label's fix falls on other spending.

**Couples.** Two earners replace a lot through Social Security, so the need floor drops low salaries in WM P1: only about 20% of draws are under $150k.

**Rides along.** `tax_torpedo` fires in 24% to 42% of pre-retiree P2 and P3 draws. In WM P1, `niit` fires in about 40% and `rmd_pressure` in about 50% (P2 about 15%, P3 under 10%). In pre-retiree P2, `income_floor_gap` sits near its 30% ceiling (Social Security covers about 0.4 of spending); in P3 it is 8% to 20%.

**Opportunity.** `reduce_spending` from the first retired year to `planning_year`, sized to the line.

**P5** on WS. **P8** hides `expenses` (`health_expenses` in the PS-H and PM-H cells), so total spending cannot be computed. Hiding `health_expenses` alone would not do it in the other cells: visible spending already crosses both lines in about 90% of their draws.

### ES WS

```yaml
# ES-1-WS  elevated_spending, Working single, age 30 to 50, salary 60k to 150k, retires at 62 to 67 and claims the year after
# (65.25+ after retiring at 62, so the bridge is at most 2 years and the claim comes after 65).
# Healthy elsewhere: saves 17-20% of salary with the match (LS line 15%), balance 0.95-1.10 of the
# age multiple (LB line 0.75), bridge at most 2 years (UB line 3), retires at 62+ (UE line 55).
# P1 textbook. KEY DIAL: retirement spending 93-100% of salary (never above gross pay) with savings
# covering at least 55% of salary (Fidelity: 80% of income, 45% from savings).
code: ES
cell: WS
persona: working_single
p1:
  helpers:
    _ret_age: {uniform_int: [62, 67]}  # retirement age (last working year)
    _claim_frac: {uniform: [0.0, 0.7]}
    _hsa_on: {choice: [0, 1]}
    _career: {uniform: [0.85, 1.0]}  # career-average indexed earnings as a share of today's salary (for the PIA)
    _spend: {uniform: [0.93, 1.0]}  # KEY DIAL: retirement spending (expenses + health) as a share of salary; 93-100%, never above gross pay
    _bal: {uniform: [0.95, 1.1]}  # balance as a share of the age multiple (LB line 0.75)
    _pre_sh: {uniform: [0.7, 0.85]}  # pre-tax share of the balance; 3% HSA when used, the rest taxable
    _save: {uniform: [0.17, 0.2]}  # total saving rate, employer match included (LS line 0.15)
    _pia1: {expr: "(0.9 * min((_career * salary / 12), 1286) + 0.32 * max(0, min((_career * salary / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary / 12), 15375) - 7749))"}  # monthly PIA from 2026 bend points (1,286 / 7,749), wages capped at 184,500
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {uniform_int: [1976, 1996]}
    spouse_birth_year: {fixed: null}
    ss_age: {expr: "max(65.25 if _ret_age <= 62 else 66.0, _ret_age + 1.0) + _claim_frac"}  # claims the year after retiring, at 66 or later (65.25+ after retiring at 62, so the bridge is at most 2 years and the claim is after 65)
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: single}
    target_asset_mix: {uniform_int: [3, 4]}
    salary: {uniform: [60000, 150000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {fixed: 0}
    ss_income: {expr: "12 * _pia1 * claim_factor(ss_age)"}  # PIA at ss_age
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [7000, 11000]}
    balance_pre: {expr: "_pre_sh * _bal * multiple_target(age(2026)) * salary"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "(_save - match_percent) * salary - contribution_hsa - contribution_roth"}
    balance_roth: {fixed: 0}  # no Roth money keeps bracket_usage quiet
    contribution_roth: {expr: "max(0, (_save - match_percent) * salary - contribution_hsa - pretax_limit(2026))"}  # Roth only for deferrals above the pre-tax limit (the 150k catch-up rule)
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * 0.03 * _bal * multiple_target(age(2026)) * salary"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "(1 - _pre_sh - 0.03 * _hsa_on) * _bal * multiple_target(age(2026)) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "spending_ratio() > 0.80"
    - "savings_need_ratio() > 0.45"
    - "savings_need_ratio() >= 0.55"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 133000"
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [13000, 31000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-2-WS  elevated_spending, Working single, age 30 to 50, salary 60k to 150k, retires at 62 to 67 and claims the year after
# P2 marginal: the P1 household with spending moved just inside the line, 3-12% above the binding
# Fidelity line max(80% of salary, Social Security + 45% of salary), at most 100% of salary.
p2:
  set:
    _over: {uniform: [0.03, 0.12]}  # KEY DIAL: how far retirement spending sits above the binding Fidelity line, max(80% of salary, Social Security + 45% of salary)
    _spend: {expr: "(1 + _over) * max(0.80, ss_income / salary + 0.45)"}  # retirement spending (expenses + health) / salary
  constraints:
    - "spending_ratio() > 0.80"
    - "savings_need_ratio() > 0.45"
    - "spending_ratio() <= 1.0"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 133000"
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [5000, 16000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-3-WS  elevated_spending, Working single, age 30 to 50, salary 60k to 150k, retires at 62 to 67 and claims the year after
# P3 near miss: the P1 household with spending 60-72% of salary, 10-25% under the 80% line.
p3:
  set:
    _spend: {uniform: [0.6, 0.72]}  # KEY DIAL: retirement spending (expenses + health) / salary, 10-25% under the 80% line
  constraints:
    - "spending_ratio() <= 0.72"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 133000"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### ES WM

```yaml
# ES-1-WM  elevated_spending, Working couple, age 32 to 50, household salary 100k to 250k, both earn (spouse 30-50%), retires at 62
# to 67 and claims the year after (65.25+ after retiring at 62: bridge at most 2 years).
# Healthy elsewhere: saves 17-20% of salary with the match (LS line 15%), balance 0.95-1.10 of the
# age multiple (LB line 0.75), bridge at most 2 years (UB line 3), retires at 62+ (UE line 55).
# P1 textbook. KEY DIAL: retirement spending 93-100% of salary (never above gross pay) with savings
# covering at least 56% of salary (Fidelity: 80% of income, 45% from savings).
code: ES
cell: WM
persona: working_couple
p1:
  helpers:
    _ret_age: {uniform_int: [62, 67]}  # retirement age (last working year)
    _claim_frac: {uniform: [0.0, 0.7]}
    _hsa_on: {choice: [0, 1]}
    _career: {uniform: [0.85, 1.0]}  # career-average indexed earnings as a share of today's salary (for the PIA)
    _spend: {uniform: [0.93, 1.0]}  # KEY DIAL: retirement spending (expenses + health) as a share of salary; 93-100%, never above gross pay
    _bal: {uniform: [0.95, 1.1]}  # balance as a share of the age multiple (LB line 0.75)
    _pre_sh: {uniform: [0.7, 0.85]}  # pre-tax share of the balance; 3% HSA when used, the rest taxable
    _save: {uniform: [0.17, 0.2]}  # total saving rate, employer match included (LS line 0.15)
    _spouse_gap: {uniform_int: [0, 4]}
    _pia1: {expr: "(0.9 * min((_career * salary * (1 - spouse_salary_share) / 12), 1286) + 0.32 * max(0, min((_career * salary * (1 - spouse_salary_share) / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary * (1 - spouse_salary_share) / 12), 15375) - 7749))"}  # monthly PIA from 2026 bend points (1,286 / 7,749), wages capped at 184,500
    _pia2: {expr: "(0.9 * min((_career * salary * spouse_salary_share / 12), 1286) + 0.32 * max(0, min((_career * salary * spouse_salary_share / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary * spouse_salary_share / 12), 15375) - 7749))"}
    _spf: {expr: "1 - max(0, 67 - ss_age) * 12 * 25 / 3600"}  # spousal top-up factor: reduced 25/36% a month before 67, no delayed credits
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {uniform_int: [1976, 1994]}
    spouse_birth_year: {expr: "birth_year + _spouse_gap"}
    ss_age: {expr: "max(65.25 if _ret_age <= 62 else 66.0, _ret_age + 1.0) + _claim_frac"}  # claims the year after retiring, at 66 or later (65.25+ after retiring at 62, so the bridge is at most 2 years and the claim is after 65)
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: married}
    target_asset_mix: {uniform_int: [3, 4]}
    salary: {uniform: [100000, 250000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {uniform: [0.3, 0.5]}
    ss_income: {expr: "12 * ((_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2) * _spf)"}  # own benefits at the claim factor, plus the spousal top-up (no delayed credits on it)
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [12000, 20000]}
    balance_pre: {expr: "_pre_sh * _bal * multiple_target(age(2026)) * salary"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "(_save - match_percent) * salary - contribution_hsa - contribution_roth"}
    balance_roth: {fixed: 0}  # no Roth money keeps bracket_usage quiet
    contribution_roth: {expr: "max(0, (_save - match_percent) * salary - contribution_hsa - pretax_limit(2026))"}  # Roth only for deferrals above the pre-tax limit (the 150k catch-up rule)
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * 0.03 * _bal * multiple_target(age(2026)) * salary"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "(1 - _pre_sh - 0.03 * _hsa_on) * _bal * multiple_target(age(2026)) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "spending_ratio() > 0.80"
    - "savings_need_ratio() > 0.45"
    - "savings_need_ratio() >= 0.56"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 222000"
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [25000, 48000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-2-WM  elevated_spending, Working couple, age 32 to 50, household salary 100k to 250k, both earn (spouse 30-50%), retires at 62
# P2 marginal: the P1 household with spending moved just inside the line, 3-12% above the binding
# Fidelity line max(80% of salary, Social Security + 45% of salary), at most 100% of salary.
p2:
  set:
    _over: {uniform: [0.03, 0.12]}  # KEY DIAL: how far retirement spending sits above the binding Fidelity line, max(80% of salary, Social Security + 45% of salary)
    _spend: {expr: "(1 + _over) * max(0.80, ss_income / salary + 0.45)"}  # retirement spending (expenses + health) / salary
  constraints:
    - "spending_ratio() > 0.80"
    - "savings_need_ratio() > 0.45"
    - "spending_ratio() <= 1.0"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 222000"
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [11000, 26000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-3-WM  elevated_spending, Working couple, age 32 to 50, household salary 100k to 250k, both earn (spouse 30-50%), retires at 62
# P3 near miss: the P1 household with spending 60-72% of salary, 10-25% under the 80% line.
p3:
  set:
    _spend: {uniform: [0.6, 0.72]}  # KEY DIAL: retirement spending (expenses + health) / salary, 10-25% under the 80% line
  constraints:
    - "spending_ratio() <= 0.72"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 222000"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### ES PS

```yaml
# ES-1-PS  elevated_spending, Pre-retiree single, age 57 to 63, salary 70k to 180k, retires at 62 to 67 within 1 to 6 years
# (last working year 2026 to 2031) and claims the year after (65.25+ after retiring at 62).
# Healthy elsewhere: saves 17.5-20.5% with the match (high earners defer more pre-tax to keep 2026 MAGI
# under the Roth phase-out), balance 0.98-1.15 of the age multiple and 6% further ahead per year of
# retiring before 65, so spending cut to the line funds the plan; bridge at most 2 years; retires 62+.
# Ages 55-56 are left out: retiring by 2031 means retiring at 60-61, which needs a bridge of 3+ years
# (UB's line) or a claim at 62 (ss_bridge fires in every draw).
# P1 textbook. KEY DIAL: retirement spending 93-100% of salary (never above gross pay) with savings
# covering at least 55% of salary (Fidelity: 80% of income, 45% from savings).
code: ES
cell: PS
persona: pre_retiree_single
p1:
  helpers:
    _age: {uniform_int: [57, 63]}
    _ret_lo: {expr: "max(62, _age + 0)"}
    _ret_hi: {expr: "min(67, _age + 5)"}
    _u: {uniform: [0.0, 0.999]}
    _ret_age: {expr: "_ret_lo + floor(_u * (_ret_hi - _ret_lo + 1))"}  # retirement age 62-67, within 1 to 6 years (last working year 2026 to 2031)
    _claim_frac: {uniform: [0.0, 0.7]}
    _hsa_on: {choice: [0, 1]}
    _career: {uniform: [0.85, 1.0]}  # career-average indexed earnings as a share of today's salary (for the PIA)
    _spend: {uniform: [0.93, 1.0]}  # KEY DIAL: retirement spending (expenses + health) as a share of salary; 93-100%, never above gross pay
    _b0: {uniform: [0.98, 1.15]}  # balance as a share of the age multiple for a household retiring at 65 or later (LB line 0.75)
    _bal: {expr: "_b0 * (1 + 0.06 * max(0, 65 - _ret_age))"}  # balance / age multiple; 6% further ahead per year of retiring before 65, so the plan at the spending line is funded
    _pre_sh: {uniform: [0.65, 0.85]}  # pre-tax share of the balance; 3% HSA when used, the rest taxable
    _save: {uniform: [0.175, 0.205]}  # total saving rate, employer match included (LS line 0.15)
    _pia1: {expr: "(0.9 * min((_career * salary / 12), 1286) + 0.32 * max(0, min((_career * salary / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary / 12), 15375) - 7749))"}  # monthly PIA from 2026 bend points (1,286 / 7,749), wages capped at 184,500
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {fixed: null}
    ss_age: {expr: "max(65.25 if _ret_age <= 62 else 66.0, _ret_age + 1.0) + _claim_frac"}  # claims the year after retiring, at 66 or later (65.25+ after retiring at 62, so the bridge is at most 2 years and the claim is after 65)
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: single}
    target_asset_mix: {uniform_int: [3, 4]}
    salary: {uniform: [70000, 180000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {fixed: 0}
    ss_income: {expr: "12 * _pia1 * claim_factor(ss_age)"}  # PIA at ss_age
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [7000, 12000]}
    balance_pre: {expr: "_pre_sh * _bal * multiple_target(age(2026)) * salary"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "max((_save - match_percent) * salary - contribution_hsa - contribution_roth, min(pretax_limit(2026), salary - contribution_hsa + 0.02 * balance_taxable - 138000))"}  # employee pre-tax deferrals; high earners defer more (up to the pre-tax limit) to keep 2026 MAGI under the Roth phase-out
    balance_roth: {fixed: 0}  # no Roth money keeps bracket_usage quiet
    contribution_roth: {expr: "max(0, (_save - match_percent) * salary - contribution_hsa - pretax_limit(2026))"}  # Roth only for deferrals above the pre-tax limit (the 150k catch-up rule)
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false]}  # equal odds (global default 0.8/0.2) keeps income_floor_gap under 30% in P2
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * 0.03 * _bal * multiple_target(age(2026)) * salary"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "(1 - _pre_sh - 0.03 * _hsa_on) * _bal * multiple_target(age(2026)) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "spending_ratio() > 0.80"
    - "savings_need_ratio() > 0.45"
    - "savings_need_ratio() >= 0.55"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "magi_2026() <= 140000"
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [13000, 34000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-2-PS  elevated_spending, Pre-retiree single, age 57 to 63, salary 70k to 180k, retires at 62 to 67 within 1 to 6 years
# P2 marginal: the P1 household with spending moved just inside the line, 0.5-6% above the
# binding Fidelity line max(80% of salary, Social Security + 45% of salary).
p2:
  set:
    _over: {uniform: [0.005, 0.06]}  # KEY DIAL: how far retirement spending sits above the binding Fidelity line, max(80% of salary, Social Security + 45% of salary)
    _spend: {expr: "(1 + _over) * max(0.80, ss_income / salary + 0.45)"}  # retirement spending (expenses + health) / salary
  constraints:
    - "spending_ratio() > 0.80"
    - "savings_need_ratio() > 0.45"
    - "spending_ratio() <= 1.0"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "magi_2026() <= 140000"
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [3000, 14000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-3-PS  elevated_spending, Pre-retiree single, age 57 to 63, salary 70k to 180k, retires at 62 to 67 within 1 to 6 years
# P3 near miss: the P1 household with spending 60-72% of salary, 10-25% under the 80% line.
p3:
  set:
    _spend: {uniform: [0.6, 0.72]}  # KEY DIAL: retirement spending (expenses + health) / salary, 10-25% under the 80% line
  constraints:
    - "spending_ratio() <= 0.72"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "magi_2026() <= 140000"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### ES PM

```yaml
# ES-1-PM  elevated_spending, Pre-retiree couple, age 57 to 63, household salary 120k to 300k, one earner (about 30% of draws) or a
# spouse earning 20-50%; retires at 62 to 67 within 1 to 6 years and claims the year after.
# Healthy elsewhere: saves 17.5-20.5% with the match (high earners defer more pre-tax to keep 2026 MAGI
# under the Roth phase-out), balance 0.98-1.15 of the age multiple and 6% further ahead per year of
# retiring before 65, so spending cut to the line funds the plan; bridge at most 2 years; retires 62+.
# Ages 55-56 are left out: retiring by 2031 means retiring at 60-61, which needs a bridge of 3+ years
# (UB's line) or a claim at 62 (ss_bridge fires in every draw).
# P1 textbook. KEY DIAL: retirement spending 93-100% of salary (never above gross pay) with savings
# covering at least 55% of salary (Fidelity: 80% of income, 45% from savings).
code: ES
cell: PM
persona: pre_retiree
p1:
  helpers:
    _age: {uniform_int: [57, 63]}
    _ret_lo: {expr: "max(62, _age + 0)"}
    _ret_hi: {expr: "min(67, _age + 5)"}
    _u: {uniform: [0.0, 0.999]}
    _ret_age: {expr: "_ret_lo + floor(_u * (_ret_hi - _ret_lo + 1))"}  # retirement age 62-67, within 1 to 6 years (last working year 2026 to 2031)
    _claim_frac: {uniform: [0.0, 0.7]}
    _hsa_on: {choice: [0, 1]}
    _career: {uniform: [0.85, 1.0]}  # career-average indexed earnings as a share of today's salary (for the PIA)
    _spend: {uniform: [0.93, 1.0]}  # KEY DIAL: retirement spending (expenses + health) as a share of salary; 93-100%, never above gross pay
    _b0: {uniform: [0.98, 1.15]}  # balance as a share of the age multiple for a household retiring at 65 or later (LB line 0.75)
    _bal: {expr: "_b0 * (1 + 0.06 * max(0, 65 - _ret_age))"}  # balance / age multiple; 6% further ahead per year of retiring before 65, so the plan at the spending line is funded
    _pre_sh: {uniform: [0.65, 0.85]}  # pre-tax share of the balance; 3% HSA when used, the rest taxable
    _save: {uniform: [0.175, 0.205]}  # total saving rate, employer match included (LS line 0.15)
    _spouse_gap: {uniform_int: [0, 4]}
    _two: {choice: [0, 1], weights: [0.3, 0.7]}
    _sh: {uniform: [0.2, 0.5]}
    _pia1: {expr: "(0.9 * min((_career * salary * (1 - spouse_salary_share) / 12), 1286) + 0.32 * max(0, min((_career * salary * (1 - spouse_salary_share) / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary * (1 - spouse_salary_share) / 12), 15375) - 7749))"}  # monthly PIA from 2026 bend points (1,286 / 7,749), wages capped at 184,500
    _pia2: {expr: "(0.9 * min((_career * salary * spouse_salary_share / 12), 1286) + 0.32 * max(0, min((_career * salary * spouse_salary_share / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary * spouse_salary_share / 12), 15375) - 7749))"}
    _spf: {expr: "1 - max(0, 67 - ss_age) * 12 * 25 / 3600"}  # spousal top-up factor: reduced 25/36% a month before 67, no delayed credits
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {expr: "birth_year + _spouse_gap"}
    ss_age: {expr: "max(65.25 if _ret_age <= 62 else 66.0, _ret_age + 1.0) + _claim_frac"}  # claims the year after retiring, at 66 or later (65.25+ after retiring at 62, so the bridge is at most 2 years and the claim is after 65)
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: married}
    target_asset_mix: {uniform_int: [3, 4]}
    salary: {uniform: [120000, 300000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {expr: "_two * _sh"}  # one earner (0) or a spouse earning 0.2-0.5 of salary
    ss_income: {expr: "12 * ((_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2) * _spf)"}  # own benefits at the claim factor, plus the spousal top-up (no delayed credits on it)
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [12000, 20000]}
    balance_pre: {expr: "_pre_sh * _bal * multiple_target(age(2026)) * salary"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "max((_save - match_percent) * salary - contribution_hsa - contribution_roth, min(pretax_limit(2026), salary - contribution_hsa + 0.02 * balance_taxable - 223000))"}  # employee pre-tax deferrals; high earners defer more (up to the pre-tax limit) to keep 2026 MAGI under the Roth phase-out
    balance_roth: {fixed: 0}  # no Roth money keeps bracket_usage quiet
    contribution_roth: {expr: "max(0, (_save - match_percent) * salary - contribution_hsa - pretax_limit(2026))"}  # Roth only for deferrals above the pre-tax limit (the 150k catch-up rule)
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false]}  # equal odds (global default 0.8/0.2) keeps income_floor_gap under 30% in P2
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * 0.03 * _bal * multiple_target(age(2026)) * salary"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "(1 - _pre_sh - 0.03 * _hsa_on) * _bal * multiple_target(age(2026)) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "spending_ratio() > 0.80"
    - "savings_need_ratio() > 0.45"
    - "savings_need_ratio() >= 0.55"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "magi_2026() <= 225000"
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [25000, 57000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-2-PM  elevated_spending, Pre-retiree couple, age 57 to 63, household salary 120k to 300k, one earner (about 30% of draws) or a
# P2 marginal: the P1 household with spending moved just inside the line, 0.5-6% above the
# binding Fidelity line max(80% of salary, Social Security + 45% of salary).
p2:
  set:
    _over: {uniform: [0.005, 0.06]}  # KEY DIAL: how far retirement spending sits above the binding Fidelity line, max(80% of salary, Social Security + 45% of salary)
    _spend: {expr: "(1 + _over) * max(0.80, ss_income / salary + 0.45)"}  # retirement spending (expenses + health) / salary
  constraints:
    - "spending_ratio() > 0.80"
    - "savings_need_ratio() > 0.45"
    - "spending_ratio() <= 1.0"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "magi_2026() <= 225000"
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [5000, 20000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-3-PM  elevated_spending, Pre-retiree couple, age 57 to 63, household salary 120k to 300k, one earner (about 30% of draws) or a
# P3 near miss: the P1 household with spending 60-72% of salary, 10-25% under the 80% line.
p3:
  set:
    _spend: {uniform: [0.6, 0.72]}  # KEY DIAL: retirement spending (expenses + health) / salary, 10-25% under the 80% line
  constraints:
    - "spending_ratio() <= 0.72"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "magi_2026() <= 225000"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### ES PS-H

```yaml
# ES-1-PS-H  elevated_spending, Pre-retiree single, age 57 to 63, salary 70k to 180k, retires at 62 to 67 within 1 to 6 years
# (last working year 2026 to 2031) and claims the year after (65.25+ after retiring at 62).
# Healthy elsewhere: saves 17.5-20.5% with the match (high earners defer more pre-tax to keep 2026 MAGI
# under the Roth phase-out), balance 0.98-1.15 of the age multiple and 6% further ahead per year of
# retiring before 65, so spending cut to the line funds the plan; bridge at most 2 years; retires 62+.
# Ages 55-56 are left out: retiring by 2031 means retiring at 60-61, which needs a bridge of 3+ years
# (UB's line) or a claim at 62 (ss_bridge fires in every draw).
# P1 textbook, healthcare variant. Health costs are what carry spending past the line: with ordinary
# health costs the household would be under one of the lines. KEY DIAL: spending 12-24% above the
# binding Fidelity line max(80% of salary, Social Security + 45% of salary), at most 100% of salary.
code: ES
cell: PS-H
persona: pre_retiree_single
p1:
  helpers:
    _age: {uniform_int: [57, 63]}
    _ret_lo: {expr: "max(62, _age + 0)"}
    _ret_hi: {expr: "min(67, _age + 5)"}
    _u: {uniform: [0.0, 0.999]}
    _ret_age: {expr: "_ret_lo + floor(_u * (_ret_hi - _ret_lo + 1))"}  # retirement age 62-67, within 1 to 6 years (last working year 2026 to 2031)
    _claim_frac: {uniform: [0.0, 0.7]}
    _hsa_on: {choice: [0, 1]}
    _career: {uniform: [0.85, 1.0]}  # career-average indexed earnings as a share of today's salary (for the PIA)
    _over: {uniform: [0.12, 0.24]}  # KEY DIAL: how far retirement spending sits above the binding Fidelity line, max(80% of salary, Social Security + 45% of salary)
    _spend: {expr: "(1 + _over) * max(0.80, ss_income / salary + 0.45)"}  # retirement spending (expenses + health) / salary
    _b0: {uniform: [0.98, 1.15]}  # balance as a share of the age multiple for a household retiring at 65 or later (LB line 0.75)
    _bal: {expr: "_b0 * (1 + 0.06 * max(0, 65 - _ret_age))"}  # balance / age multiple; 6% further ahead per year of retiring before 65, so the plan at the spending line is funded
    _pre_sh: {uniform: [0.65, 0.85]}  # pre-tax share of the balance; 3% HSA when used, the rest taxable
    _save: {uniform: [0.175, 0.205]}  # total saving rate, employer match included (LS line 0.15)
    _pia1: {expr: "(0.9 * min((_career * salary / 12), 1286) + 0.32 * max(0, min((_career * salary / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary / 12), 15375) - 7749))"}  # monthly PIA from 2026 bend points (1,286 / 7,749), wages capped at 184,500
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {fixed: null}
    ss_age: {expr: "max(65.25 if _ret_age <= 62 else 66.0, _ret_age + 1.0) + _claim_frac"}  # claims the year after retiring, at 66 or later (65.25+ after retiring at 62, so the bridge is at most 2 years and the claim is after 65)
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: single}
    target_asset_mix: {uniform_int: [3, 4]}
    salary: {uniform: [70000, 180000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {fixed: 0}
    ss_income: {expr: "12 * _pia1 * claim_factor(ss_age)"}  # PIA at ss_age
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [21000, 32000]}  # KEY DIAL (healthcare variant): health costs 21-32k a year, against about 9k ordinary
    balance_pre: {expr: "_pre_sh * _bal * multiple_target(age(2026)) * salary"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "max((_save - match_percent) * salary - contribution_hsa - contribution_roth, min(pretax_limit(2026), salary - contribution_hsa + 0.02 * balance_taxable - 138000))"}  # employee pre-tax deferrals; high earners defer more (up to the pre-tax limit) to keep 2026 MAGI under the Roth phase-out
    balance_roth: {fixed: 0}  # no Roth money keeps bracket_usage quiet
    contribution_roth: {expr: "max(0, (_save - match_percent) * salary - contribution_hsa - pretax_limit(2026))"}  # Roth only for deferrals above the pre-tax limit (the 150k catch-up rule)
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false]}  # equal odds (global default 0.8/0.2) keeps income_floor_gap under 30% in P2
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * 0.03 * _bal * multiple_target(age(2026)) * salary"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "(1 - _pre_sh - 0.03 * _hsa_on) * _bal * multiple_target(age(2026)) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "spending_ratio() > 0.80"
    - "savings_need_ratio() > 0.45"
    - "spending_ratio() <= 1.0"
    - "(expenses + 9000) / salary <= 0.79 or (expenses + 9000 - ss_income) / salary <= 0.44"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "magi_2026() <= 140000"
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [12000, 23000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-2-PS-H  elevated_spending, Pre-retiree single, age 57 to 63, salary 70k to 180k, retires at 62 to 67 within 1 to 6 years
# P2 marginal, healthcare variant: the P1 household (same health costs) with spending just inside the
# line, 0.5-6% above the binding Fidelity line; ordinary health costs would leave it under.
p2:
  set:
    _over: {uniform: [0.005, 0.06]}  # KEY DIAL: how far retirement spending sits above the binding Fidelity line, max(80% of salary, Social Security + 45% of salary)
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [3000, 14000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-3-PS-H  elevated_spending, Pre-retiree single, age 57 to 63, salary 70k to 180k, retires at 62 to 67 within 1 to 6 years
# P3 near miss, healthcare variant: the same elevated health costs held under the line, total spending
# 60-72% of salary (10-25% under the 80% line), lifestyle spending at least 35% of salary.
p3:
  set:
    _spend: {uniform: [0.6, 0.72]}  # KEY DIAL: retirement spending (expenses + health) / salary, 10-25% under the 80% line
  constraints:
    - "spending_ratio() <= 0.72"
    - "expenses >= 0.35 * salary"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "magi_2026() <= 140000"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### ES PM-H

```yaml
# ES-1-PM-H  elevated_spending, Pre-retiree couple, age 57 to 63, household salary 120k to 300k, one earner (about 30% of draws) or a
# spouse earning 20-50%; retires at 62 to 67 within 1 to 6 years and claims the year after.
# Healthy elsewhere: saves 17.5-20.5% with the match (high earners defer more pre-tax to keep 2026 MAGI
# under the Roth phase-out), balance 0.98-1.15 of the age multiple and 6% further ahead per year of
# retiring before 65, so spending cut to the line funds the plan; bridge at most 2 years; retires 62+.
# Ages 55-56 are left out: retiring by 2031 means retiring at 60-61, which needs a bridge of 3+ years
# (UB's line) or a claim at 62 (ss_bridge fires in every draw).
# P1 textbook, healthcare variant. Health costs are what carry spending past the line: with ordinary
# health costs the household would be under one of the lines. KEY DIAL: spending 12-24% above the
# binding Fidelity line max(80% of salary, Social Security + 45% of salary), at most 100% of salary.
code: ES
cell: PM-H
persona: pre_retiree
p1:
  helpers:
    _age: {uniform_int: [57, 63]}
    _ret_lo: {expr: "max(62, _age + 0)"}
    _ret_hi: {expr: "min(67, _age + 5)"}
    _u: {uniform: [0.0, 0.999]}
    _ret_age: {expr: "_ret_lo + floor(_u * (_ret_hi - _ret_lo + 1))"}  # retirement age 62-67, within 1 to 6 years (last working year 2026 to 2031)
    _claim_frac: {uniform: [0.0, 0.7]}
    _hsa_on: {choice: [0, 1]}
    _career: {uniform: [0.85, 1.0]}  # career-average indexed earnings as a share of today's salary (for the PIA)
    _over: {uniform: [0.12, 0.24]}  # KEY DIAL: how far retirement spending sits above the binding Fidelity line, max(80% of salary, Social Security + 45% of salary)
    _spend: {expr: "(1 + _over) * max(0.80, ss_income / salary + 0.45)"}  # retirement spending (expenses + health) / salary
    _b0: {uniform: [0.98, 1.15]}  # balance as a share of the age multiple for a household retiring at 65 or later (LB line 0.75)
    _bal: {expr: "_b0 * (1 + 0.06 * max(0, 65 - _ret_age))"}  # balance / age multiple; 6% further ahead per year of retiring before 65, so the plan at the spending line is funded
    _pre_sh: {uniform: [0.65, 0.85]}  # pre-tax share of the balance; 3% HSA when used, the rest taxable
    _save: {uniform: [0.175, 0.205]}  # total saving rate, employer match included (LS line 0.15)
    _spouse_gap: {uniform_int: [0, 4]}
    _two: {choice: [0, 1], weights: [0.3, 0.7]}
    _sh: {uniform: [0.2, 0.5]}
    _pia1: {expr: "(0.9 * min((_career * salary * (1 - spouse_salary_share) / 12), 1286) + 0.32 * max(0, min((_career * salary * (1 - spouse_salary_share) / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary * (1 - spouse_salary_share) / 12), 15375) - 7749))"}  # monthly PIA from 2026 bend points (1,286 / 7,749), wages capped at 184,500
    _pia2: {expr: "(0.9 * min((_career * salary * spouse_salary_share / 12), 1286) + 0.32 * max(0, min((_career * salary * spouse_salary_share / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary * spouse_salary_share / 12), 15375) - 7749))"}
    _spf: {expr: "1 - max(0, 67 - ss_age) * 12 * 25 / 3600"}  # spousal top-up factor: reduced 25/36% a month before 67, no delayed credits
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {expr: "birth_year + _spouse_gap"}
    ss_age: {expr: "max(65.25 if _ret_age <= 62 else 66.0, _ret_age + 1.0) + _claim_frac"}  # claims the year after retiring, at 66 or later (65.25+ after retiring at 62, so the bridge is at most 2 years and the claim is after 65)
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: married}
    target_asset_mix: {uniform_int: [3, 4]}
    salary: {uniform: [120000, 300000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {expr: "_two * _sh"}  # one earner (0) or a spouse earning 0.2-0.5 of salary
    ss_income: {expr: "12 * ((_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2) * _spf)"}  # own benefits at the claim factor, plus the spousal top-up (no delayed credits on it)
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [36000, 52000]}  # KEY DIAL (healthcare variant): health costs 36-52k a year, against about 16k ordinary
    balance_pre: {expr: "_pre_sh * _bal * multiple_target(age(2026)) * salary"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "max((_save - match_percent) * salary - contribution_hsa - contribution_roth, min(pretax_limit(2026), salary - contribution_hsa + 0.02 * balance_taxable - 223000))"}  # employee pre-tax deferrals; high earners defer more (up to the pre-tax limit) to keep 2026 MAGI under the Roth phase-out
    balance_roth: {fixed: 0}  # no Roth money keeps bracket_usage quiet
    contribution_roth: {expr: "max(0, (_save - match_percent) * salary - contribution_hsa - pretax_limit(2026))"}  # Roth only for deferrals above the pre-tax limit (the 150k catch-up rule)
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false]}  # equal odds (global default 0.8/0.2) keeps income_floor_gap under 30% in P2
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * 0.03 * _bal * multiple_target(age(2026)) * salary"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "(1 - _pre_sh - 0.03 * _hsa_on) * _bal * multiple_target(age(2026)) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "spending_ratio() > 0.80"
    - "savings_need_ratio() > 0.45"
    - "spending_ratio() <= 1.0"
    - "(expenses + 16000) / salary <= 0.79 or (expenses + 16000 - ss_income) / salary <= 0.44"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "magi_2026() <= 225000"
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [21000, 35000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-2-PM-H  elevated_spending, Pre-retiree couple, age 57 to 63, household salary 120k to 300k, one earner (about 30% of draws) or a
# P2 marginal, healthcare variant: the P1 household (same health costs) with spending just inside the
# line, 0.5-6% above the binding Fidelity line; ordinary health costs would leave it under.
p2:
  set:
    _over: {uniform: [0.005, 0.06]}  # KEY DIAL: how far retirement spending sits above the binding Fidelity line, max(80% of salary, Social Security + 45% of salary)
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [5000, 21000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
# ES-3-PM-H  elevated_spending, Pre-retiree couple, age 57 to 63, household salary 120k to 300k, one earner (about 30% of draws) or a
# P3 near miss, healthcare variant: the same elevated health costs held under the line, total spending
# 60-72% of salary (10-25% under the 80% line), lifestyle spending at least 35% of salary.
p3:
  set:
    _spend: {uniform: [0.6, 0.72]}  # KEY DIAL: retirement spending (expenses + health) / salary, 10-25% under the 80% line
  constraints:
    - "spending_ratio() <= 0.72"
    - "expenses >= 0.35 * salary"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.8"
    - "bridge_years() <= 2"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre >= 0"
    - "contribution_pre <= pretax_limit(2026)"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "magi_2026() <= 225000"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

## LB: low_balance

The household holds under 75% of the savings-to-salary multiple for its age. On the median path it runs out, and saving 5% of salary more or working two more years halves the shortfall (in the pre-retiree cells only the two extra years reliably do).

**Isolation needs real margins.** Spending is drawn independently of the balance, and both the savings need and saving sit clearly healthy:

- savings need 0.34 to 0.42 for working cells and 0.23 to 0.34 for pre-retirees;
- spending at most 0.76 of salary;
- saving 16.5% to 20%.

The check is a counterfactual: raise only the balance to 0.80 of the multiple, and the plan should last. In every final P1 no draw still runs out. In the first round, where spending followed the balance, 12% to 62% still did.

**Ages.**

- **Working P1 cells start at 35.** Below that, with healthy saving and spending, the balance is too small a share of retirement wealth to cause a shortfall.
- **Pre-retiree cells are 59 to 63, with the last working year 2031 at the latest.** That is the retire-at-64 narrowing above.

**Selectors.** P1 needs a screen depletion window: 85 to 92 for working cells, 88 to 94 for pre-retirees. Without it, LB fires in 40% to 50% of working draws and 60% to 80% of pre-retiree draws. The rest either last, or run out too early for either fix to halve the shortfall.

**P2 is borderline in one corner only.** For working cells that corner is ages 40 to 50 (42 to 50 for WM), last working age 64 (claims at 66), and a savings need near 0.42. Narrowing P2 to it raises the pass rate from 1% to 6% to about 20%. Pre-retiree P2 draws the need from the top of P1's range and selects with `funded_ratio() >= 0.98`.

**P3 has no window.** A window would create shortfalls with no cause.

**`income_floor_gap` is a real co-claim of borderline LB households.** They claim at 66, Social Security covers under half of spending, and delaying to 70 helps. Its rate depends on the asset mix: in P2 it fires in 70% to 80% of draws at mix 3, about 30% at mix 4 to 6, and about 20% at mix 5 to 6. Working cells therefore use mix 5 to 6 with `annuity_ok` fixed false.

**Rides along.**

- **Pre-retiree cells:** `tax_torpedo` fires in about 50% to 85%.
- **P2:** `rmd_pressure` fires in about 20% to 30% of PM draws and under 10% in the other cells.
- **P3 near misses:** they last on the median path, but `shortfall_risk` still fires in 19% to 41% (Monte Carlo success under 0.75), so it is not listed as absent.
- **WM:** `niit` fires in about 20% (the threshold is not indexed).

**Opportunity.** Working cells: `raise_savings` of 5% of salary through `retirement_year`, or `delay_retirement` by two years. Pre-retiree cells: `delay_retirement` by two years only. Saving 5% more halves about a quarter to a half of their shortfalls, while working two more years halves all of them.

**P5** on WS. **P8** hides `balance_pre`, so the balance against the multiple cannot be computed.

### LB WS

```yaml
# LB-1-WS  low_balance, working single, P1 textbook.
# Age 35-50, salary 60k-150k. Holds only 5-45% of the savings-to-salary multiple for its age (KEY DIAL).
# Outcome selector: the screen projection (2.6% real) runs out at 85-92, late enough that saving 5%
# more or working two more years halves the shortfall; this window does most of the redrawing.
# Without it low_balance fires in about 40-50% of draws: the rest last, or run out too early for
# either fix to halve the shortfall. How well the window matches the full mccheck is untested.
# Spending is drawn independently of the balance, so raising only the balance to the line's
# neighbourhood (0.80 of the multiple) makes the plan last: the shortfall has the balance as its one cause.
# Ages 30-34 of the cell are left out: with saving and spending this healthy, a balance under the line
# at those ages is too small a share of retirement wealth to run the household out before 92.
# Other causes held clearly healthy in all three LB working specs: saves 16.5-20% of pay (match and
# HSA included; LS line 15%); savings need (retirement spending above Social Security) 0.34-0.42 of
# salary and total spending at most 76% of salary (ES fires only above both 0.45 and 0.80);
# bridge_years() <= 1 (UB needs 3+); separates at 64+ (UE needs under 55).
# LB working specs retire at 64-67 (LB-2 at 64), not 62-67: bridge_years() <= 1 with the ss_bridge
# avoid rule (ss_age >= 66) needs a last working age of 64 or more.
# target_asset_mix is 5-6 (60-70% stocks, usual at these ages) instead of the global 3-6, and
# annuity_ok is fixed false: both keep income_floor_gap from riding along in most borderline draws.
# In LB-2, income_floor_gap (the delay-to-70 fix lifts MC success 5+ points) fires in 70-80% of
# draws at mix 3, about 30% at mix 4-6 and about 20% at mix 5-6; allowing annuities raises it in LB-2-WS.
code: LB
cell: WS
persona: working_single
p1:
  helpers:
    _age: {uniform_int: [35, 50]}
    _ret_age: {uniform_int: [64, 67]}  # last working age; 64+ because ss_age >= 66 and bridge_years() <= 1
    _ss_off: {uniform: [0.0, 0.9]}  # claims at the first retired age + 0-0.9, never before 66
    _career: {uniform: [0.78, 0.95]}  # career-average earnings against today's pay (for the PIA)
    _aime: {expr: "min(salary * _career / 12, 15375)"}
    _pia: {expr: "12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))"}
    _need: {uniform: [0.34, 0.42]}  # retirement spending above Social Security / salary (ES need line 0.45)
    _sr: {uniform: [0.165, 0.2]}  # total saving / salary, match and HSA included (LS line 0.15; held 10%+ clear)
    _bal: {uniform: [0.05, 0.45]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
    _tax_sh: {uniform: [0.05, 0.15]}
    _hsa_on: {choice: [0, 1]}
    _hsa_bal: {uniform: [0.0, 0.03]}  # HSA share of the balance when the HSA is used
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {fixed: null}
    ss_age: {expr: "max(66.0, _ret_age + 1 + _ss_off)"}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: single}
    target_asset_mix: {uniform_int: [5, 6]}  # 60-70% stocks (global default 3-6; see header)
    salary: {uniform: [60000, 150000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {fixed: 0}
    ss_income: {expr: "_pia * claim_factor(ss_age)"}
    expenses: {expr: "_need * salary + ss_income - health_expenses"}
    health_expenses: {uniform: [7000, 11000]}
    balance_pre: {expr: "_bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "min(pretax_limit(2026), max(0, (_sr - match_percent) * salary - contribution_hsa))"}
    balance_roth: {fixed: 0}  # no Roth money, which keeps bracket_usage quiet
    contribution_roth: {expr: "max(0, (_sr - match_percent) * salary - contribution_hsa) - contribution_pre"}
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {fixed: false}  # keeps the income_floor_gap fix to the claiming delay
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * _hsa_bal * _bal * multiple_target(_age) * salary"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "_tax_sh * _bal * multiple_target(_age) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "balance_ratio() <= 0.45"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 133000"
    - "median_depletion_year() >= birth_year + 85"
    - "median_depletion_year() <= birth_year + 92"
  opportunities:
    - scenario: low_balance
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [4000, 7000]
      note: 5% of salary more
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: 'an alternative: work two more years'}
# LB-2-WS  low_balance, working single, P2 marginal.
# As LB-1-WS, but the balance sits just under the line (65-74.5% of the age multiple) and the
# screen projection runs out at 86-94 (borderline; the checker's median path runs out in about
# half the draws). With saving and spending held healthy, a balance this close to the line runs
# short only in one corner of LB-1's household, so the ranges are narrowed to it: age 40-50, last
# working age 64 (claims at 66), savings need at the top of LB-1's range (0.395-0.42).
# On LB-1's full ranges a borderline selector passes only a few percent of draws, and the households
# it keeps are mostly these anyway (median age 47-48, last working age 64, need about 0.40).
# income_floor_gap rides along in about 20% of draws: for a borderline household claiming
# at 66 with Social Security under half of spending, delaying to 70 is a real improvement.
p2:
  set:
    _age: {uniform_int: [40, 50]}
    _ret_age: {fixed: 64}  # last working age; 64+ because ss_age >= 66 and bridge_years() <= 1
    _need: {uniform: [0.395, 0.42]}  # retirement spending above Social Security / salary (ES need line 0.45)
    _bal: {uniform: [0.65, 0.745]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
  constraints:
    - "balance_ratio() >= 0.65"
    - "balance_ratio() < 0.75"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 133000"
    - "median_depletion_year() >= birth_year + 86"
    - "median_depletion_year() <= birth_year + 94"
  opportunities:
    - scenario: low_balance
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [5000, 7000]
      note: 5% of salary more
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: 'an alternative: work two more years'}
# LB-3-WS  low_balance, working single, P3 near miss.
# As LB-1-WS, but the balance is 83-97% of the age multiple (10-30% over the 0.75 line).
# No depletion window: LB-1's window selects draws that run out, and with a healthy balance and the
# same spending construction the screen projection lasts to the planning year in every draw.
# shortfall_risk (MC success under 0.75) still rides along in about 30-45% of draws: the median
# path lasts but the plan is not MC-safe, so a near-miss label should not assume MC success.
p3:
  set:
    _bal: {uniform: [0.83, 0.97]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
  constraints:
    - "balance_ratio() >= 0.825"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 133000"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### LB WM

```yaml
# LB-1-WM  low_balance, working couple (both earn, spouse share 0.3-0.5), P1 textbook.
# Age 35-50, household salary 100k-250k. Holds only 5-45% of the savings-to-salary multiple for its age (KEY DIAL).
# Outcome selector: the screen projection (2.6% real) runs out at 85-92, late enough that saving 5%
# more or working two more years halves the shortfall; this window does most of the redrawing.
# Without it low_balance fires in about 40-50% of draws: the rest last, or run out too early for
# either fix to halve the shortfall. How well the window matches the full mccheck is untested.
# Spending is drawn independently of the balance, so raising only the balance to the line's
# neighbourhood (0.80 of the multiple) makes the plan last: the shortfall has the balance as its one cause.
# Ages 32-34 of the cell are left out: with saving and spending this healthy, a balance under the line
# at those ages is too small a share of retirement wealth to run the household out before 92.
# Other causes held clearly healthy in all three LB working specs: saves 16.5-20% of pay (match and
# HSA included; LS line 15%); savings need (retirement spending above Social Security) 0.34-0.42 of
# salary and total spending at most 76% of salary (ES fires only above both 0.45 and 0.80);
# bridge_years() <= 1 (UB needs 3+); separates at 64+ (UE needs under 55).
# LB working specs retire at 64-67 (LB-2 at 64), not 62-67: bridge_years() <= 1 with the ss_bridge
# avoid rule (ss_age >= 66) needs a last working age of 64 or more.
# target_asset_mix is 5-6 (60-70% stocks, usual at these ages) instead of the global 3-6, and
# annuity_ok is fixed false: both keep income_floor_gap from riding along in most borderline draws.
# In LB-2, income_floor_gap (the delay-to-70 fix lifts MC success 5+ points) fires in 70-80% of
# draws at mix 3, about 30% at mix 4-6 and about 20% at mix 5-6; allowing annuities raises it in LB-2-WS.
# Couples' two benefits make Social Security a larger share of salary, so the WM specs draw the
# savings need up to the lower of 0.42 and 0.76 minus that share (a plain draw redraws about half
# the time on the spending cap); WS draws it uniformly and redraws spending over 0.76.
code: LB
cell: WM
persona: working_couple
p1:
  helpers:
    _age: {uniform_int: [35, 50]}
    _spouse_gap: {uniform_int: [0, 4]}
    _ret_age: {uniform_int: [64, 67]}  # last working age; 64+ because ss_age >= 66 and bridge_years() <= 1
    _ss_off: {uniform: [0.0, 0.9]}  # claims at the first retired age + 0-0.9, never before 66
    _career: {uniform: [0.78, 0.95]}  # career-average earnings against today's pay (for the PIA)
    _aime1: {expr: "min(salary * (1 - spouse_salary_share) * _career / 12, 15375)"}
    _aime2: {expr: "min(salary * spouse_salary_share * _career / 12, 15375)"}
    _pia1: {expr: "12 * (0.9 * min(_aime1, 1286) + 0.32 * max(0, min(_aime1, 7749) - 1286) + 0.15 * max(0, _aime1 - 7749))"}
    _pia2: {expr: "12 * (0.9 * min(_aime2, 1286) + 0.32 * max(0, min(_aime2, 7749) - 1286) + 0.15 * max(0, _aime2 - 7749))"}
    _spf: {expr: "1 - max(0, 67 - ss_age) * 12 * 25 / 3600"}  # spousal top-up factor: reduced 25/36% a month before 67, no delayed credits
    _need: {expr: "0.34 + _nd * (min(0.42, 0.76 - ss_income / salary) - 0.34)"}  # savings need (spending above Social Security) / salary: 0.34 up to 0.42, kept so spending <= 0.76
    _nd: {uniform: [0.0, 1.0]}  # position of the need inside its range
    _sr: {uniform: [0.165, 0.2]}  # total saving / salary, match and HSA included (LS line 0.15; held 10%+ clear)
    _bal: {uniform: [0.05, 0.45]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
    _tax_sh: {uniform: [0.05, 0.15]}
    _hsa_on: {choice: [0, 1]}
    _hsa_bal: {uniform: [0.0, 0.03]}  # HSA share of the balance when the HSA is used
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {expr: "birth_year + _spouse_gap"}
    ss_age: {expr: "max(66.0, _ret_age + 1 + _ss_off)"}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: married}
    target_asset_mix: {uniform_int: [5, 6]}  # 60-70% stocks (global default 3-6; see header)
    salary: {uniform: [100000, 250000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {uniform: [0.3, 0.5]}
    ss_income: {expr: "(_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2) * _spf"}  # own benefits at the claim factor, plus the spousal top-up (no delayed credits on it)
    expenses: {expr: "_need * salary + ss_income - health_expenses"}
    health_expenses: {uniform: [12000, 20000]}
    balance_pre: {expr: "_bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "min(pretax_limit(2026), max(0, (_sr - match_percent) * salary - contribution_hsa))"}
    balance_roth: {fixed: 0}  # no Roth money, which keeps bracket_usage quiet
    contribution_roth: {expr: "max(0, (_sr - match_percent) * salary - contribution_hsa) - contribution_pre"}
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {fixed: false}  # keeps the income_floor_gap fix to the claiming delay
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * _hsa_bal * _bal * multiple_target(_age) * salary"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "_tax_sh * _bal * multiple_target(_age) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "balance_ratio() <= 0.45"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 222000"
    - "median_depletion_year() >= birth_year + 85"
    - "median_depletion_year() <= birth_year + 92"
  opportunities:
    - scenario: low_balance
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [7000, 12000]
      note: 5% of salary more
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: 'an alternative: work two more years'}
# LB-2-WM  low_balance, working couple (both earn, spouse share 0.3-0.5), P2 marginal.
# As LB-1-WM, but the balance sits just under the line (65-74.5% of the age multiple) and the
# screen projection runs out at 86-94 (borderline; the checker's median path runs out in about
# half the draws). With saving and spending held healthy, a balance this close to the line runs
# short only in one corner of LB-1's household, so the ranges are narrowed to it: age 42-50, last
# working age 64 (claims at 66), savings need at the top of LB-1's range (0.395-0.42).
# On LB-1's full ranges a borderline selector passes only a few percent of draws, and the households
# it keeps are mostly these anyway (median age 47-48, last working age 64, need about 0.40).
# income_floor_gap rides along in about 20% of draws: for a borderline household claiming
# at 66 with Social Security under half of spending, delaying to 70 is a real improvement.
p2:
  set:
    _age: {uniform_int: [42, 50]}
    _ret_age: {fixed: 64}  # last working age; 64+ because ss_age >= 66 and bridge_years() <= 1
    _need: {expr: "0.395 + _nd * (min(0.42, 0.76 - ss_income / salary) - 0.395)"}  # savings need (spending above Social Security) / salary: 0.395 up to 0.42, kept so spending <= 0.76
    _bal: {uniform: [0.65, 0.745]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
  constraints:
    - "balance_ratio() >= 0.65"
    - "balance_ratio() < 0.75"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 222000"
    - "median_depletion_year() >= birth_year + 86"
    - "median_depletion_year() <= birth_year + 94"
  opportunities:
    - scenario: low_balance
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [8000, 12000]
      note: 5% of salary more
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: 'an alternative: work two more years'}
# LB-3-WM  low_balance, working couple (both earn, spouse share 0.3-0.5), P3 near miss.
# As LB-1-WM, but the balance is 83-97% of the age multiple (10-30% over the 0.75 line).
# No depletion window: LB-1's window selects draws that run out, and with a healthy balance and the
# same spending construction the screen projection lasts to the planning year in every draw.
# shortfall_risk (MC success under 0.75) still rides along in about 30-45% of draws: the median
# path lasts but the plan is not MC-safe, so a near-miss label should not assume MC success.
p3:
  set:
    _bal: {uniform: [0.83, 0.97]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
  constraints:
    - "balance_ratio() >= 0.825"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= household_deferral_limit(2026)"
    - "magi_2026() <= 222000"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### LB PS

```yaml
# LB-1-PS  low_balance, pre-retiree single, P1 textbook.
# Holds only 35-62% of the savings-to-salary multiple for its age (KEY DIAL). Outcome selector: the
# screen projection runs out at 88-94, where two more working years still halve the shortfall.
# Without the window low_balance fires in about 60-80% of draws (the rest last, or run out too
# early for the fixes to halve it); how well it matches the full mccheck is untested.
# Age 59-63, not the cell's 55-63: retiring by 2031 at 64 or later (needed for
# bridge_years() <= 1 under the ss_bridge avoid rule ss_age >= 66) is impossible before 59.
# Salary 70k-180k is drawn; about 70k-155k survives the roth_phaseout avoid line
# (magi_2026() <= 133000): above that, pre-tax deferrals and the HSA cannot bring MAGI under it.
# Other causes held healthy: saves 16.5-20% of pay (LS line 15%); spending is modest, with a savings
# need of 0.23-0.34 of salary on top of Social Security (ES needs over 0.45 and spending over 0.80);
# guaranteed coverage >= 0.50 keeps income_floor_gap quiet; bridge_years() <= 1 (UB needs 3+).
# The need is drawn independently of the balance in all three LB pre-retiree specs.
# tax_torpedo rides along in most draws (allowed side test).
code: LB
cell: PS
persona: pre_retiree_single
p1:
  helpers:
    _age: {uniform_int: [59, 63]}
    _yl: {uniform_int: [0, 5]}  # last working year 2026 + _yl, at most 2031
    _ret_age: {expr: "min(67, max(64, _age + _yl))"}  # last working age; 64+ because ss_age >= 66 and bridge_years() <= 1
    _ss_off: {uniform: [0.0, 0.9]}  # claims at the first retired age + 0-0.9, never before 66
    _career: {uniform: [0.8, 0.95]}  # career-average earnings against today's pay (for the PIA)
    _aime: {expr: "min(salary * _career / 12, 15375)"}
    _pia: {expr: "12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))"}
    _need: {uniform: [0.23, 0.34]}  # retirement spending above Social Security / salary (ES need line 0.45)
    _sr: {uniform: [0.165, 0.2]}  # total saving / salary, match and HSA included (LS line 0.15; held 10%+ clear)
    _bal: {uniform: [0.35, 0.62]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
    _tax_sh: {uniform: [0.05, 0.15]}
    _hsa_on: {choice: [0, 1]}
    _hsa_bal: {uniform: [0.0, 0.03]}  # HSA share of the balance when the HSA is used
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {fixed: null}
    ss_age: {expr: "max(66.0, _ret_age + 1 + _ss_off)"}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: single}
    target_asset_mix: {uniform_int: [3, 6]}
    salary: {uniform: [70000, 180000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {fixed: 0}
    ss_income: {expr: "_pia * claim_factor(ss_age)"}
    expenses: {expr: "_need * salary + ss_income - health_expenses"}
    health_expenses: {uniform: [7000, 12000]}
    balance_pre: {expr: "_bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "min(pretax_limit(2026), max(0, (_sr - match_percent) * salary - contribution_hsa))"}
    balance_roth: {fixed: 0}  # no Roth money, which keeps bracket_usage quiet
    contribution_roth: {expr: "max(0, (_sr - match_percent) * salary - contribution_hsa) - contribution_pre"}
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {fixed: false}  # keeps the income_floor_gap fix to the claiming delay
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * _hsa_bal * _bal * multiple_target(_age) * salary"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "_tax_sh * _bal * multiple_target(_age) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "balance_ratio() <= 0.62"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_year <= 2031"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 133000"
    - "guaranteed_coverage() >= 0.50"
    - "median_depletion_year() >= birth_year + 88"
    - "median_depletion_year() <= birth_year + 94"
  opportunities:
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years; saving 5% more halves only about a quarter to a half of these shortfalls}
# LB-2-PS  low_balance, pre-retiree single, P2 marginal.
# As LB-1-PS, but the balance sits just under the line (65-74.5% of the age multiple) and the
# shortfall is borderline (screen funded_ratio() >= 0.98). The savings need is drawn from the top of
# LB-1's range (0.27-0.34): the selector keeps only those draws anyway, and drawing them directly
# keeps the pass rate up.
p2:
  set:
    _need: {uniform: [0.27, 0.34]}  # retirement spending above Social Security / salary (ES need line 0.45)
    _bal: {uniform: [0.65, 0.745]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
  constraints:
    - "balance_ratio() >= 0.65"
    - "balance_ratio() < 0.75"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_year <= 2031"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 133000"
    - "guaranteed_coverage() >= 0.50"
    - "funded_ratio() >= 0.98"
  opportunities:
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years; saving 5% more halves only about a quarter to a half of these shortfalls}
# LB-3-PS  low_balance, pre-retiree single, P3 near miss.
# As LB-1-PS, but the balance is 83-97% of the age multiple and there is no depletion window (it
# would select shortfalls with no cause): the household lasts on the median path in all but a rare
# draw (under 1%, running out at 94).
# shortfall_risk still rides along in some draws (MC success under 0.75).
p3:
  set:
    _bal: {uniform: [0.83, 0.97]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
  constraints:
    - "balance_ratio() >= 0.825"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_year <= 2031"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 133000"
    - "guaranteed_coverage() >= 0.50"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### LB PM

```yaml
# LB-1-PM  low_balance, pre-retiree couple, P1 textbook.
# Holds only 35-62% of the savings-to-salary multiple for its age (KEY DIAL). Outcome selector: the
# screen projection runs out at 88-94, where two more working years still halve the shortfall.
# Without the window low_balance fires in about 60-80% of draws (the rest last, or run out too
# early for the fixes to halve it); how well it matches the full mccheck is untested.
# Age 59-63, not the cell's 55-63: retiring by 2031 at 64 or later (needed for
# bridge_years() <= 1 under the ss_bridge avoid rule ss_age >= 66) is impossible before 59.
# Household salary 120k-300k is drawn; about 120k-260k survives the roth_phaseout avoid
# line (magi_2026() <= 222000): above that, pre-tax deferrals and the HSA cannot bring MAGI under it.
# 30% of draws are one-earner couples (spouse share 0, spousal benefit); the rest have a spouse share
# of 0.15-0.5. ss_income adds the spousal top-up at the spousal reduction factor, without delayed credits.
# Other causes held healthy: saves 16.5-20% of pay (LS line 15%); spending is modest, with a savings
# need of 0.23-0.34 of salary on top of Social Security (ES needs over 0.45 and spending over 0.80);
# guaranteed coverage >= 0.50 keeps income_floor_gap quiet; bridge_years() <= 1 (UB needs 3+).
# The need is drawn independently of the balance in all three LB pre-retiree specs.
# tax_torpedo rides along in most draws (allowed side test).
code: LB
cell: PM
persona: pre_retiree
p1:
  helpers:
    _age: {uniform_int: [59, 63]}
    _spouse_gap: {uniform_int: [0, 4]}
    _yl: {uniform_int: [0, 5]}  # last working year 2026 + _yl, at most 2031
    _ret_age: {expr: "min(67, max(64, _age + _yl))"}  # last working age; 64+ because ss_age >= 66 and bridge_years() <= 1
    _ss_off: {uniform: [0.0, 0.9]}  # claims at the first retired age + 0-0.9, never before 66
    _career: {uniform: [0.8, 0.95]}  # career-average earnings against today's pay (for the PIA)
    _two: {choice: [0, 1], weights: [0.3, 0.7]}  # 0 = one earner (30% of draws), 1 = both earn
    _sh: {uniform: [0.15, 0.5]}  # spouse's share of household salary when both earn
    _aime1: {expr: "min(salary * (1 - spouse_salary_share) * _career / 12, 15375)"}
    _aime2: {expr: "min(salary * spouse_salary_share * _career / 12, 15375)"}
    _pia1: {expr: "12 * (0.9 * min(_aime1, 1286) + 0.32 * max(0, min(_aime1, 7749) - 1286) + 0.15 * max(0, _aime1 - 7749))"}
    _pia2: {expr: "12 * (0.9 * min(_aime2, 1286) + 0.32 * max(0, min(_aime2, 7749) - 1286) + 0.15 * max(0, _aime2 - 7749))"}
    _spf: {expr: "1 - max(0, 67 - ss_age) * 12 * 25 / 3600"}  # spousal top-up factor: reduced 25/36% a month before 67, no delayed credits
    _need: {uniform: [0.23, 0.34]}  # retirement spending above Social Security / salary (ES need line 0.45)
    _sr: {uniform: [0.165, 0.2]}  # total saving / salary, match and HSA included (LS line 0.15; held 10%+ clear)
    _bal: {uniform: [0.35, 0.62]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
    _tax_sh: {uniform: [0.05, 0.15]}
    _hsa_on: {choice: [0, 1]}
    _hsa_bal: {uniform: [0.0, 0.03]}  # HSA share of the balance when the HSA is used
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {expr: "birth_year + _spouse_gap"}
    ss_age: {expr: "max(66.0, _ret_age + 1 + _ss_off)"}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: married}
    target_asset_mix: {uniform_int: [3, 6]}
    salary: {uniform: [120000, 300000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {expr: "_two * _sh"}
    ss_income: {expr: "(_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2) * _spf"}  # own benefits at the claim factor, plus the spousal top-up (no delayed credits on it)
    expenses: {expr: "_need * salary + ss_income - health_expenses"}
    health_expenses: {uniform: [12000, 20000]}
    balance_pre: {expr: "_bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "min(pretax_limit(2026), max(0, (_sr - match_percent) * salary - contribution_hsa))"}
    balance_roth: {fixed: 0}  # no Roth money, which keeps bracket_usage quiet
    contribution_roth: {expr: "max(0, (_sr - match_percent) * salary - contribution_hsa) - contribution_pre"}
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {fixed: false}  # keeps the income_floor_gap fix to the claiming delay
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * _hsa_bal * _bal * multiple_target(_age) * salary"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "_tax_sh * _bal * multiple_target(_age) * salary"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "balance_ratio() <= 0.62"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_year <= 2031"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 222000"
    - "guaranteed_coverage() >= 0.50"
    - "median_depletion_year() >= birth_year + 88"
    - "median_depletion_year() <= birth_year + 94"
  opportunities:
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years; saving 5% more halves only about a quarter to a half of these shortfalls}
# LB-2-PM  low_balance, pre-retiree couple, P2 marginal.
# As LB-1-PM, but the balance sits just under the line (65-74.5% of the age multiple) and the
# shortfall is borderline (screen funded_ratio() >= 0.98). The savings need is drawn from the top of
# LB-1's range (0.27-0.34): the selector keeps only those draws anyway, and drawing them directly
# keeps the pass rate up.
p2:
  set:
    _need: {uniform: [0.27, 0.34]}  # retirement spending above Social Security / salary (ES need line 0.45)
    _bal: {uniform: [0.65, 0.745]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
  constraints:
    - "balance_ratio() >= 0.65"
    - "balance_ratio() < 0.75"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_year <= 2031"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 222000"
    - "guaranteed_coverage() >= 0.50"
    - "funded_ratio() >= 0.98"
  opportunities:
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years; saving 5% more halves only about a quarter to a half of these shortfalls}
# LB-3-PM  low_balance, pre-retiree couple, P3 near miss.
# As LB-1-PM, but the balance is 83-97% of the age multiple and there is no depletion window (it
# would select shortfalls with no cause): the household lasts on the median path in all but a rare
# draw (under 1%, running out at 94).
# shortfall_risk still rides along in some draws (MC success under 0.75).
p3:
  set:
    _bal: {uniform: [0.83, 0.97]}  # KEY DIAL: balance against the age multiple (LB line 0.75)
  constraints:
    - "balance_ratio() >= 0.825"
    - "savings_rate() >= 0.165"
    - "spending_ratio() <= 0.76"
    - "bridge_years() <= 1"
    - "retirement_year <= 2031"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))"
    - "magi_2026() <= 222000"
    - "guaranteed_coverage() >= 0.50"
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

## UB: underfunded_bridge

The household plans 3+ years between its last paycheck and its Social Security claim, and the money runs out by `claim_year()` + 5. Retiring up to three years later halves the shortfall.

**Pre-retiree cells only, ages 55 to 58.** UB fires alone only for households that retire at 56 to 58 and claim at 69 or 70, a bridge of 10 to 13 years. With the balance at 0.80+ of the multiple and spending at most 0.78 of salary, a bridge of 9 years or less is funded, so ages 59 to 63 cannot carry UB alone. Retiring at 58 passes rarely, in about 3% to 6% of draws. There are no working cells: for a household decades from retiring, whether the bridge is funded depends mostly on saving still to come, which is LS's and LB's ground.

**The dial: bridge funding.** `_fund` is savings at retirement over bridge years times spending:

| Slot | `_fund` | Line |
| --- | --- | --- |
| P1 | 0.86 to 0.94 | |
| P2 | 0.955 to 0.985 single, 0.95 to 0.98 married | about 0.985 single, 0.975 married |
| P3 | 1.09 to 1.28 single, 1.08 to 1.19 married | |

All three slots draw the same households, and only spending changes. `_spend_ref` is the spending that funds the bridge at 0.86, and every window and cap sits on it. Spending is then `_spend_ref × 0.86 / _fund`.

**Social Security coverage decides whether the fix halves.** Social Security's share of spending after the claim is what matters. Below about 0.67 at the claim, the gap after claiming dominates, and no fix halves the shortfall. The reference coverage window is 0.67 to 0.78 single and 0.69 to 0.80 married.

**P2 and P3 outcomes.**

- **P2 misses are marginal.** They run out at claim + 6 to + 17, and retiring later removes them, so they are bridge-driven too.
- **P3 is genuinely healthy.** Coverage rises with the dial: median success is 0.82 to 0.90 and `median_shortfall` is 0%.
- **PM P3 is capped at 1.19.** Above about 1.2, `income_valley` starts firing: low-bracket bridge years followed by large RMDs.

**Isolation from LB rests on the balance gate (0.83+), not on LB's fix failing.** Working two more years would halve about 33% to 100% of UB shortfalls (lowest on the P5 state flip).

**Couples.** The spouse share is 0 for 30% of draws, otherwise 0.2 to 0.5. An earning spouse's age gap is capped at retirement age − 55, so both spouses are 55+ at separation.

**Rides along.** `tax_torpedo` is about 0% in P1, 20% to 30% in P2, and 95% to 98% in PS P3. In P3, `shortfall_risk` fires in about 20% single and 30% to 35% married.

**Opportunity.** `delay_retirement` by up to three years.

**P5** on PS. **P8** hides `ss_age`, so the bridge length cannot be computed.

### UB PS

```yaml
# UB-1-PS  underfunded_bridge, pre-retiree single, P1 textbook.
# Age 55-58 in 2026, retires at 56-58 (0-3 more years of work after 2026) and plans to claim
# Social Security at 69 or 70: a 10-13 year bridge. Saves 16-19% of salary (match and HSA
# included; LS line 0.15), balance 83-93% of the age multiple (LB line 0.75), spending at
# most 0.78 of salary.
# KEY DIAL _fund: savings at retirement / (bridge years x spending), before tax and growth.
# The line (UB fires in about half the draws) is near 0.985; P1 sits at 0.86-0.94, P2 at
# 0.955-0.985 and P3 at 1.09-1.28.
# How the dial is built: _spend_ref is the spending that funds the bridge at 0.86 (P1's highest
# spending). The coverage window (0.67-0.78) and the spending cap sit on _spend_ref, so P1, P2
# and P3 draw the same households and differ only in spending: _spend = _spend_ref * 0.86 / _fund.
# P1: _fund = 0.86-0.94, so the money runs out within about a year of the claim (claim - 2 to
# claim + 3). Social Security at the claim covers about 67-84% of spending.
# Opportunity: retire later (up to 3 years). Claiming at retirement (62 at the earliest) makes
# the shortfall worse in every draw (1.4-2.6x), as the reduced benefit leaves a gap every year to 95,
# so the label should give retiring later as the fix, not claiming earlier.
# Ride-alongs: shortfall_risk and median_shortfall fire with it; tax_torpedo about 0-1%.
# Isolation: LS, ES, LB and UE stay at 0% through their gates (saving 16-19%, balance 0.83-0.93
# of the multiple, spending at most 0.78 of salary with a savings need under 0.3, separation at
# 56-58). LB's work-2-more-years fix would also halve most of these shortfalls, so isolation
# from LB rests on the balance gate, not on that fix failing.
# Coverage limits: ages 59-63 are left out on purpose (with the balance at 0.80+ of the age
# multiple and spending under 0.78 of salary, a bridge of 9 years or less is funded, so UB
# cannot fire in isolation). Retiring at 58 is rare (about 3-6%; age 58 in 2026 about 2%): its
# 10-11 year bridge needs spending above the 0.78 cap or Social Security too small a share of it.
# Salary is drawn up to $160k and tops out near $150k, not the cell's $180k: MAGI must stay at
# or under $133k (Roth phase-out avoid rule), and with 16-19% saving that cuts off the top.
code: UB
cell: PS
persona: pre_retiree_single
p1:
  helpers:
    _ret_age: {choice: [56, 57, 58], weights: [0.4, 0.35, 0.25]}  # 58 rarely passes the windows
    _u: {uniform: [0.0, 1.0]}
    _yl: {expr: "min(3, _ret_age - 55, floor(_u * (min(3, _ret_age - 55) + 1)))"}  # years of work left after 2026, age stays 55+
    _age: {expr: "_ret_age - _yl"}               # age in 2026
    _career: {uniform: [0.85, 1.0]}               # career-average earnings against today's pay
    _aime: {expr: "min(_career * salary / 12, 15375)"}
    _pia: {expr: "12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))"}
    _bal: {uniform: [0.83, 0.93]}                 # balance against the age multiple (LB line 0.75)
    _fund_ref: {fixed: 0.86}                      # reference funding: P1's highest spending
    _fund: {uniform: [0.86, 0.94]}              # KEY DIAL: bridge funding ratio (line ~0.985)
    _save: {uniform: [0.16, 0.19]}                # total saving / salary (LS line 0.15)
    _n: {expr: "_ret_age - _age + 1"}             # working years from 2026 on
    _bridge: {expr: "floor(ss_age) - _ret_age - 1"}
    _b0: {expr: "_bal * multiple_target(_age) * salary"}
    _spend_ref: {expr: "(_b0 * 1.028 ** _n + _save * salary * _n) / (_fund_ref * _bridge)"}
    _spend: {expr: "_spend_ref * _fund_ref / _fund"}  # retirement spending, health included
    _cov_ref: {expr: "ss_income / _spend_ref"}    # Social Security / spending at the reference
    _tax_yrs: {uniform: [0.3, 1.2]}               # taxable runway in years of reference spending (valley <= 2)
    _hsa_on: {choice: [0, 1]}
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {fixed: null}
    ss_age: {choice: [69.0, 70.0], weights: [0.55, 0.45]}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: single}
    target_asset_mix: {uniform_int: [3, 5]}
    salary: {uniform: [70000, 160000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {fixed: 0}
    ss_income: {expr: "_pia * claim_factor(ss_age)"}
    expenses: {expr: "_spend - health_expenses"}
    health_expenses: {uniform: [7000, 12000]}
    balance_pre: {expr: "_b0 - balance_taxable - balance_hsa - balance_roth"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "(_save - match_percent) * salary - contribution_hsa"}
    balance_roth: {fixed: 0}                      # no Roth: no penalized Roth draws before 59.5
    contribution_roth: {fixed: 0}
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * 0.03 * _b0"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "_tax_yrs * _spend_ref"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "bridge_years() >= 3"
    - "savings_rate() >= 0.155"
    - "balance_ratio() >= 0.82"
    - "_spend_ref <= 0.78 * salary"
    - "spending_ratio() <= 0.78"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre <= pretax_limit(2026)"
    - "magi_2026() <= 133000"
    - "_cov_ref >= 0.67 and _cov_ref <= 0.78"
  opportunities:
    - {scenario: underfunded_bridge, action: delay_retirement, years: [retirement_year + 1, retirement_year + 3], note: up to three years; claiming at retirement instead makes the shortfall worse}
# UB-2-PS  underfunded_bridge, pre-retiree single, P2 marginal: as P1 with the key dial just inside the line.
# P2: _fund = 0.955-0.985 (P1 0.86-0.94, line near 0.985), so the money runs out close to the claim
# + 5 line. Spending is 87%-90% of P1's highest spending; everything else is drawn as in P1.
# Misses run out just after the line (claim + 6 to + 11 in most, at most about + 17) and show a median
# shortfall with no cause test firing; retiring 3 years later removes them, so they are
# bridge-driven too and the label should read them as marginal, not unexplained.
# Opportunity: retire later (up to 3 years); claiming at retirement makes it worse.
# Ride-alongs: shortfall_risk and median_shortfall; tax_torpedo also rides along on
# about 25-30% of draws here, below the 70% ride-along bar, so the label leaves it out.
p2:
  set:
    _fund: {uniform: [0.955, 0.985]}            # KEY DIAL: just inside the line (~0.985)
  outcome_marginal: false
  opportunities:
    - {scenario: underfunded_bridge, action: delay_retirement, years: [retirement_year + 1, retirement_year + 3], note: up to three years; claiming at retirement instead makes the shortfall worse}
# UB-3-PS  underfunded_bridge, pre-retiree single, P3 near miss: as P1 with the bridge funded 10-30% past the line.
# P3: _fund = 1.09-1.28 (P1 0.86-0.94, line near 0.985), so savings carry the household through
# the bridge and Social Security covers most or all spending after the claim: the median path
# lasts to 95 in almost every draw (median_shortfall about 0%).
# The near miss comes from LOWER SPENDING, not more saving: spending is 67%-79% of P1's
# highest spending (Social Security covers about 86-114% of it after the claim); everything
# else is drawn as in P1.
# Ride-alongs: tax_torpedo fires on almost every draw here (Social Security plus pre-tax draws
# after the claim; about 0-1% in P1), so list it. shortfall_risk fires on about 20% (success < 0.75).
p3:
  set:
    _fund: {uniform: [1.09, 1.28]}              # KEY DIAL: 10-30% past the line (~0.985); bridge funded
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### UB PM

```yaml
# UB-1-PM  underfunded_bridge, pre-retiree couple, P1 textbook.
# p1 aged 55-58 in 2026, spouse 0-4 years younger (0-3 if the spouse earns); the household retires when p1 is 56-58 (0-3 more years of work
# after 2026) and both plan to claim Social Security at 69 or 70: a 10-13 year bridge for p1.
# 30% are one-earner couples (spouse share 0; the spouse takes the spousal top-up, which gets
# no delayed credits); the rest have a spouse share of 0.2-0.5, and an earning spouse is 55+
# when the household stops work (the gap is capped at p1's retirement age - 55), so the Rule
# of 55 covers both plans. Saves 16-19% of household salary (match and HSA included; LS line
# 0.15), balance 83-93% of the age multiple (LB line 0.75), spending at most 0.78 of salary.
# KEY DIAL _fund: savings at retirement / (bridge years x spending), before tax and growth.
# The line (UB fires in about half the draws) is near 0.975; P1 sits at 0.86-0.94, P2 at
# 0.95-0.98 and P3 at 1.08-1.19.
# How the dial is built: _spend_ref is the spending that funds the bridge at 0.86 (P1's highest
# spending). The coverage window (0.69-0.80) and the spending cap sit on _spend_ref, so P1, P2
# and P3 draw the same households and differ only in spending: _spend = _spend_ref * 0.86 / _fund.
# P1: _fund = 0.86-0.94, so the money runs out within about a year of the claim (claim - 2 to
# claim + 3). Social Security at the claim covers about 70-87% of spending.
# Opportunity: retire later (up to 3 years). Claiming at retirement (62 at the earliest) makes
# the shortfall worse in every draw (1.4-2.6x), as the reduced benefit leaves a gap every year to 95,
# so the label should give retiring later as the fix, not claiming earlier.
# Ride-alongs: shortfall_risk and median_shortfall fire with it; tax_torpedo about 0-1%.
# Isolation: LS, ES, LB and UE stay at 0% through their gates (saving 16-19%, balance 0.83-0.93
# of the multiple, spending at most 0.78 of salary with a savings need under 0.3, separation at
# 56-58). LB's work-2-more-years fix would also halve most of these shortfalls, so isolation
# from LB rests on the balance gate, not on that fix failing.
# Coverage limits: ages 59-63 are left out on purpose (with the balance at 0.80+ of the age
# multiple and spending under 0.78 of salary, a bridge of 9 years or less is funded, so UB
# cannot fire in isolation). Retiring at 58 is rare (about 3-6%; age 58 in 2026 about 2%): its
# 10-11 year bridge needs spending above the 0.78 cap or Social Security too small a share of it.
# Household salary is drawn up to $265k and tops out near $250k, not the cell's $300k: MAGI must
# stay at or under $222k (Roth phase-out avoid rule), and with 16-19% saving that cuts off the top.
code: UB
cell: PM
persona: pre_retiree
p1:
  helpers:
    _ret_age: {choice: [56, 57, 58], weights: [0.45, 0.35, 0.20]}  # 58 rarely passes the windows
    _u: {uniform: [0.0, 1.0]}
    _yl: {expr: "min(3, _ret_age - 55, floor(_u * (min(3, _ret_age - 55) + 1)))"}  # years of work left after 2026, age stays 55+
    _age: {expr: "_ret_age - _yl"}               # p1's age in 2026
    _two: {choice: [0, 1], weights: [0.3, 0.7]}   # 0 = one earner (30% of draws), 1 = both earn
    _sh: {uniform: [0.2, 0.5]}                    # spouse's share of household salary when both earn
    _u2: {uniform: [0.0, 1.0]}
    _spouse_gap: {expr: "floor(_u2 * ((4 if _two == 0 else min(4, _ret_age - 55)) + 1))"}  # an earning spouse is 55+ at separation
    _career: {uniform: [0.85, 1.0]}               # career-average earnings against today's pay
    _aime1: {expr: "min(_career * salary * (1 - spouse_salary_share) / 12, 15375)"}
    _aime2: {expr: "min(_career * salary * spouse_salary_share / 12, 15375)"}
    _pia1: {expr: "12 * (0.9 * min(_aime1, 1286) + 0.32 * max(0, min(_aime1, 7749) - 1286) + 0.15 * max(0, _aime1 - 7749))"}
    _pia2: {expr: "12 * (0.9 * min(_aime2, 1286) + 0.32 * max(0, min(_aime2, 7749) - 1286) + 0.15 * max(0, _aime2 - 7749))"}
    _bal: {uniform: [0.83, 0.93]}                 # balance against the age multiple (LB line 0.75)
    _fund_ref: {fixed: 0.86}                      # reference funding: P1's highest spending
    _fund: {uniform: [0.86, 0.94]}              # KEY DIAL: bridge funding ratio (line ~0.975)
    _save: {uniform: [0.16, 0.19]}                # total saving / salary (LS line 0.15)
    _n: {expr: "_ret_age - _age + 1"}             # working years from 2026 on
    _bridge: {expr: "floor(ss_age) - _ret_age - 1"}
    _b0: {expr: "_bal * multiple_target(_age) * salary"}
    _spend_ref: {expr: "(_b0 * 1.028 ** _n + _save * salary * _n) / (_fund_ref * _bridge)"}
    _spend: {expr: "_spend_ref * _fund_ref / _fund"}  # retirement spending, health included
    _cov_ref: {expr: "ss_income / _spend_ref"}    # Social Security / spending at the reference
    _tax_yrs: {uniform: [0.3, 1.2]}               # taxable runway in years of reference spending (valley <= 2)
    _hsa_on: {choice: [0, 1]}
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {expr: "birth_year + _spouse_gap"}
    ss_age: {choice: [69.0, 70.0], weights: [0.55, 0.45]}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: married}
    target_asset_mix: {uniform_int: [3, 5]}
    salary: {uniform: [120000, 265000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {expr: "_two * _sh"}
    ss_income: {expr: "(_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2)"}  # own benefits at the claim factor, plus the spousal top-up (no delayed credits on it)
    expenses: {expr: "_spend - health_expenses"}
    health_expenses: {uniform: [12000, 20000]}
    balance_pre: {expr: "_b0 - balance_taxable - balance_hsa - balance_roth"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "(_save - match_percent) * salary - contribution_hsa"}
    balance_roth: {fixed: 0}                      # no Roth: no penalized Roth draws before 59.5
    contribution_roth: {fixed: 0}
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.03, 0.05]}
    balance_hsa: {expr: "_hsa_on * 0.03 * _b0"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "_tax_yrs * _spend_ref"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "retirement_year >= 2026 and retirement_year <= 2031"
    - "bridge_years() >= 3"
    - "savings_rate() >= 0.155"
    - "balance_ratio() >= 0.82"
    - "_spend_ref <= 0.78 * salary"
    - "spending_ratio() <= 0.78"
    - "retirement_age() >= 55"
    - "valley_years() <= 2"
    - "contribution_pre <= pretax_limit(2026)"
    - "magi_2026() <= 222000"
    - "_cov_ref >= 0.69 and _cov_ref <= 0.80"
  opportunities:
    - {scenario: underfunded_bridge, action: delay_retirement, years: [retirement_year + 1, retirement_year + 3], note: up to three years; claiming at retirement instead makes the shortfall worse}
# UB-2-PM  underfunded_bridge, pre-retiree couple, P2 marginal: as P1 with the key dial just inside the line.
# P2: _fund = 0.95-0.98 (P1 0.86-0.94, line near 0.975), so the money runs out close to the claim
# + 5 line. Spending is 88%-91% of P1's highest spending; everything else is drawn as in P1.
# Misses run out just after the line (claim + 6 to + 11 in most, at most about + 17) and show a median
# shortfall with no cause test firing; retiring 3 years later removes them, so they are
# bridge-driven too and the label should read them as marginal, not unexplained.
# Opportunity: retire later (up to 3 years); claiming at retirement makes it worse.
# Ride-alongs: shortfall_risk and median_shortfall; tax_torpedo also rides along on
# about 20% of draws here, below the 70% ride-along bar, so the label leaves it out.
p2:
  set:
    _fund: {uniform: [0.95, 0.98]}              # KEY DIAL: just inside the line (~0.975)
  outcome_marginal: false
  opportunities:
    - {scenario: underfunded_bridge, action: delay_retirement, years: [retirement_year + 1, retirement_year + 3], note: up to three years; claiming at retirement instead makes the shortfall worse}
# UB-3-PM  underfunded_bridge, pre-retiree couple, P3 near miss: as P1 with the bridge funded 10-30% past the line.
# P3: _fund = 1.08-1.19 (P1 0.86-0.94, line near 0.975), so savings carry the household through
# the bridge and Social Security covers most or all spending after the claim: the median path
# lasts to 95 in almost every draw (median_shortfall about 0%).
# The near miss comes from LOWER SPENDING, not more saving: spending is 72%-80% of P1's
# highest spending (Social Security covers about 88-110% of it after the claim); everything
# else is drawn as in P1.
# Ride-alongs: tax_torpedo fires on almost every draw here (Social Security plus pre-tax draws
# after the claim; about 0-1% in P1), so list it. shortfall_risk fires on about 30-35% (success < 0.75).
# The band stops at 1.19 (11-22% past the line), not 1.27: above about 1.2 the low spending leaves
# bridge years in the low brackets before large RMDs, and income_valley starts to fire.
p3:
  set:
    _fund: {uniform: [1.08, 1.19]}              # KEY DIAL: 10-30% past the line (~0.975); bridge funded
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

## UE: underfunded_early_retirement

The household leaves work at 50 to 54, before the Rule of 55, and pays the 10% penalty on 401(k) withdrawals before 59.5. On the median path it runs out, and working to 55 halves the shortfall.

**UE households are heavy savers, not under-savers.** They save 16% to 22% and hold 0.8 to 1.8 times the age multiple, about 4 to 11 times salary at 45 to 52. They fall short only because they leave so early. `balance_ratio() <= 1.8` caps the solved balance for realism. It costs 20% to 35% of draws, mostly young households sizing for a separation at 50, but every combination of age and separation age stays covered.

**The balance is solved, not drawn.** The cell's helpers value the draws to 95 at the mix's median real return, with penalized draws grossed up for the penalty and tax. They also value the fix: the skipped draws, the extra contributions, and no penalty at 56 to 59. The pre-tax balance is set so the designed funding gap at separation (`_G`) is under the fix's value, which makes working to 55 close it. This makes the cells sensitive to the return assumption, a stated limitation.

**UB is held quiet by timing.** The bridge is always 12 to 16 years, so `bridge_years() <= 1` cannot apply. The gap is capped against the present value of draws from `claim_year()` + 8, which leaves about 3 years by construction, and the P1 draws deplete 6 or more years after the claim, clear of UB's `claim_year()` + 5 window. The P5 state flip pulls depletion into that window in about 5% of draws, where `underfunded_bridge` fires unlisted. The screen's `median_depletion_year()` matched the checker in only 9% to 11% of draws, so it cannot serve as a guard here.

**Penalties gate the claim; they are not the main loss.** They are about 20% of the median-path shortfall. Working to 55 closes the gap mostly through fewer drawdown years and more contributions. The claim reads "left before 55 with penalized access, and underfunded", not "the penalties caused the shortfall".

**Slots.**

- **P2 is marginal on the outcome, not the cause.** The funding gap is only 0.05 to 0.65 years of spending, so the median path runs out at 88 to 94 or just makes it. Almost any fix halves such a shortfall, saving 5% more included.
- **P3 crosses the Rule-of-55 line.** Separation is at 55 to 56, the fix plus at most one year, so UE drops to 0% through its age gate. `shortfall_risk` still fires in 55% to 70% (median success about 0.7), with no named cause.

**Social Security** counts the zero years after an early separation, floored at 30% of salary. **Couples** tie the Rule of 55 and the UE gate to the primary's age, as the checker does; the spouse's own Rule-of-55 status is not modeled.

**Rides along.** `early_access` fires on every UE record except the P3 near miss, and is listed. `shortfall_risk` fires on every P1 and P2. `tax_torpedo` fires in about 65% to 90% of draws (lowest in UE-1-WM and the P5 state flip) and `bracket_usage` in 10% to 30%.

**Opportunity.** `delay_retirement` to 55.

**P5** on WS. **P8** hides `balance_taxable`, so the money available before 59.5 without the penalty cannot be counted.

### UE WS

```yaml
# UE-1-WS  underfunded_early_retirement, working single, P1 textbook.
# Age 45-52 in 2026, salary 60k-150k, separates at 50-54 (no Rule of 55) with under 0.6
# years of spending in taxable money, so pre-tax draws from separation to 59 carry the 10%
# penalty. Saves 16-22% of pay (match and HSA included; LS line 15%), spends 50-66% of
# salary in retirement (ES line 80%), claims at 67.0-67.9, and holds well over the age
# multiple (LB line 0.75), so the other causes stay healthy. The funding gap at separation
# is 0.35-0.85 of the smaller of the UE fix and the UB window: the median path runs out at
# about 78 to 93 (at least 6 years after claim_year() + 5, so UB stays quiet), and working
# to 55 closes the whole gap.
#
# balance_pre is solved, not drawn. _pv is the present value at the first retired year of
# the gross pre-tax draws through 95 at the record's median real return (_g by asset mix):
# penalized draws (_dpen: 10% penalty plus single 12/22/24% brackets) at ages ret+1 to 59,
# unpenalized draws (_dmid) at 60 to 66, and post-claim draws net of Social Security
# (_dpost) at 67 to 95. Taxable money counts at the penalized gross-up (it is spent first),
# Roth and HSA money at the post-claim one. _F is the present value of the UE fix (work to
# 55: the skipped draws, the extra contributions, and no penalty at 56 to 59 under the Rule
# of 55). _Gub is the present value of the draws at ages 76 to 95 (from
# claim_year() + 8), so a gap under it leaves the money lasting past the UB window
# (claim_year() + 5) with about 3 years to spare for the model's error against the checker.
# The solved gap _G sets the shortfall.
#
# Realism guards: balance_ratio() <= 1.8 caps the solved balance (about 8x salary at 45,
# 11.5x at 52). Social Security is a PIA on career-average pay that counts the zero years
# after separation (a 35-year record from age 20), floored at 30% of salary.
#
# Expected co-fires: early_access in every record (any UE record has penalized pre-59.5
# draws, which is that test's definition), shortfall_risk, and the tax side tests
# tax_torpedo and bracket_usage. The other four shortfall causes stay quiet.
code: UE
cell: WS
persona: working_single
secondary:
  - {id: early_access, role: secondary, expected: present, note: every UE record pays the pre-59.5 penalty}
p1:
  helpers:
    _age: {uniform_int: [45, 52]}
    _ret_age: {uniform_int: [50, 54]}
    _ss_off: {uniform: [0.0, 0.9]}
    _cb: {uniform: [0.78, 0.95]}            # career-average pay over a full 35-year record, share of today's
    _career: {expr: "_cb * min(1, (_ret_age - 20) / 35)"}   # zero years after separation lower the 35-year average
    _aime: {expr: "min(salary * _career / 12, 15375)"}
    _pia: {expr: "12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))"}
    _spend: {uniform: [0.50, 0.66]}
    _sr: {uniform: [0.16, 0.22]}
    _tax_yrs: {uniform: [0.0, 0.6]}
    _roth_sh: {uniform: [0.0, 0.3]}
    _hsa_on: {choice: [0, 1]}
    _hsa_bal: {uniform: [2000, 15000]}
    _q: {uniform: [0.35, 0.85]}
    _g: {expr: "1.0270 if target_asset_mix == 3 else (1.0287 if target_asset_mix == 4 else (1.0301 if target_asset_mix == 5 else 1.0313))"}
    _v: {expr: "1 / _g"}
    _nw: {expr: "_ret_age - _age + 1"}
    _k: {expr: "55 - _ret_age"}
    _npen: {expr: "59 - _ret_age"}
    _nb: {expr: "66 - _ret_age"}
    _sn: {expr: "_g * (_g ** _nw - 1) / (_g - 1)"}
    _S: {expr: "expenses + health_expenses"}
    _dpen: {expr: "max((_S - 2180) / 0.78, (_S - 8830) / 0.68, (_S - 11266) / 0.66)"}
    _dmid: {expr: "max((_S - 2180) / 0.88, (_S - 8830) / 0.78, (_S - 11266) / 0.76)"}
    _dpost: {expr: "max(_S - ss_income, (_S - 0.915 * ss_income - 1815) / 0.9, (_S - 0.898 * ss_income - 2426) / 0.88, (_S - 0.813 * ss_income - 9281) / 0.78)"}
    _kpen: {expr: "_dpen / _S"}
    _kpost: {expr: "_dpost / max(1, _S - ss_income)"}
    _pv: {expr: "(_dpen * (1 - _v ** _npen) + _dmid * (1 - _v ** 7) * _v ** _npen + _dpost * (1 - _v ** 29) * _v ** _nb) / (1 - _v)"}
    _C: {expr: "contribution_pre + match_percent * salary + contribution_hsa"}
    _F: {expr: "((_dpen + _C) * (1 - _v ** _k) + (_dpen - _dmid) * (1 - _v ** 4) * _v ** _k) / (1 - _v)"}
    _Gub: {expr: "_dpost * (1 - _v ** 20) * _v ** (75 - _ret_age) / (1 - _v)"}   # draws at 76-95
    _G: {expr: "_q * min(_F, _Gub)"}
    _other_f: {expr: "balance_taxable * _g ** _nw * _kpen + (balance_roth * _g ** _nw + balance_hsa * _g ** _nw + contribution_hsa * _sn) * _kpost + (contribution_pre + match_percent * salary) * _sn"}
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {fixed: null}
    ss_age: {expr: "67.0 + _ss_off"}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: single}
    target_asset_mix: {uniform_int: [3, 6]}
    salary: {uniform: [60000, 150000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {fixed: 0}
    ss_income: {expr: "_pia * claim_factor(ss_age)"}
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [7000, 11000]}
    balance_pre: {expr: "(_pv - _G - _other_f) / _g ** _nw"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "min(pretax_limit(2026), max(match_percent * salary, (_sr - match_percent) * salary - contribution_hsa))"}
    balance_roth: {expr: "_roth_sh * salary"}
    contribution_roth: {fixed: 0}
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.02, 0.05]}
    balance_hsa: {expr: "_hsa_on * _hsa_bal"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "_tax_yrs * (expenses + health_expenses)"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "retirement_year >= 2026"
    - "retirement_age() < 55"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.80"
    - "spending_ratio() <= 0.78"
    - "valley_years() <= 2"
    - "magi_2026() <= 133000"
    - "balance_ratio() <= 1.8"              # realism: no more than a heavy saver could have built
    - "ss_income >= 0.30 * salary"          # realism: benefit in the usual band for the salary
  opportunities:
    - {scenario: underfunded_early_retirement, action: delay_retirement, years: [retirement_year + 1, birth_year + 55], note: 'work to 55, when the Rule of 55 lets the 401(k) pay out without the penalty'}
# UE-2-WS  underfunded_early_retirement, working single, P2 marginal.
# The P1 household (age 45-52, salary 60k-150k, separates at 50-54 with little taxable
# money, saves 16-22%, spends 50-66% of salary, claims at 67) with the key dial, the funding
# gap at separation, moved to the line: the gap is only 0.05-0.65 years of spending, so the
# median path runs out in the plan's last few years, or just makes it. Working to 55 always
# closes the gap; whether the median path falls short at all is borderline.
#
# P2 sets the gap directly (_G = _gs * _S), far under _Gub, so the median path runs out
# at 88-94 if at all.
#
#
p2:
  set:
    _gs: {uniform: [0.05, 0.65]}          # funding gap at separation in years of spending: borderline
    _G: {expr: "_gs * _S"}
  opportunities:
    - {scenario: underfunded_early_retirement, action: delay_retirement, years: [retirement_year + 1, birth_year + 55], note: 'work to 55, when the Rule of 55 lets the 401(k) pay out without the penalty'}
# UE-3-WS  underfunded_early_retirement, working single, P3 near miss.
# The P1 household, balances solved exactly as in P1 for a separation at 50-54, but it
# keeps working and separates at 55-56 instead, just past the Rule-of-55 line: that is the
# UE fix (work to 55) plus at most one more year. 401(k) draws are penalty-free and the
# extra years close the funding gap, so the median path lasts.
# Saving, spending, balance and claiming stay as in P1, so no other cause fires either.
#
#
#
# Expected co-fires: shortfall_risk still fires in about 55-70% of records (success median
# about 0.7) with no shortfall cause firing and no median-path shortfall; tax_torpedo and
# rmd_pressure are tax side tests. early_access does not fire (no penalized years).
p3:
  set:
    _sep: {uniform_int: [55, 56]}           # actual separation: just past the Rule-of-55 line
    _career: {expr: "_cb * min(1, (_sep - 20) / 35)"}   # zero years after separation lower the 35-year average
    retirement_year: {expr: "birth_year + _sep"}
  constraints:
    - "_ret_age >= _age"                   # same households as P1
    - "retirement_age() >= 55"             # near miss: the Rule of 55 makes 401(k) draws penalty-free
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.80"
    - "spending_ratio() <= 0.78"
    - "valley_years() <= 2"
    - "magi_2026() <= 133000"
    - "balance_ratio() <= 1.8"              # realism: no more than a heavy saver could have built
    - "ss_income >= 0.30 * salary"          # realism: benefit in the usual band for the salary
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

### UE WM

```yaml
# UE-1-WM  underfunded_early_retirement, working couple, P1 textbook.
# Primary 45-52 in 2026, spouse 0-4 years younger, household salary 100k-250k with the
# spouse earning 30-50%. The household separates when the primary is 50-54 (no Rule of
# 55) with under 0.6 years of spending in taxable money, so pre-tax draws until the
# primary is 59 carry the 10% penalty. Saves 16-22% of pay (match and HSA included; LS line
# 15%), spends 50-66% of salary in retirement (ES line 80%), both claim at 67.0-67.9, and
# the balance sits well over the age multiple (LB line 0.75). The funding gap at separation
# is 0.35-0.85 of the smaller of the UE fix and the UB window: the median path runs out at
# about 78 to 93 (at least 6 years after claim_year() + 5, so UB stays quiet), and working
# to 55 closes the whole gap. The Rule of 55 and the UE gate follow the primary's age; the
# younger spouse separates in the same year.
#
# balance_pre is solved, not drawn. _pv is the present value at the first retired year of
# the gross pre-tax draws through 95 at the record's median real return (_g by asset mix):
# penalized draws (_dpen: 10% penalty plus joint 10/12/22/24% brackets) at ages ret+1 to
# 59, unpenalized draws (_dmid) at 60 to 66, post-claim draws net of Social Security
# (_dpost) at 67 to 95, plus the spouse's share of benefits missing until the younger
# spouse claims. Taxable money counts at the penalized gross-up (it is spent first), Roth
# and HSA money at the post-claim one. _F is the present value of the UE fix (work to 55:
# the skipped draws, the extra contributions, and no penalty at 56 to 59 under the Rule of
# 55). _Gub is the present value of the draws at ages 76 to 95 (from
# claim_year() + 8), so a gap under it leaves the money lasting past the UB window
# (claim_year() + 5) with about 3 years to spare for the model's error against the checker.
# The solved gap _G sets the shortfall.
#
# Realism guards: balance_ratio() <= 1.8 caps the solved balance (about 8x salary at 45,
# 11.5x at 52). Social Security is a PIA on career-average pay that counts the zero years
# after separation (a 35-year record from age 20; the younger spouse's record stops at a
# younger age), with the spousal top-up to half the primary's, at the claiming factor,
# floored at 30% of household salary.
#
# Expected co-fires: early_access in every record (any UE record has penalized pre-59.5
# draws, which is that test's definition), shortfall_risk, and the tax side tests
# tax_torpedo and bracket_usage. The other four shortfall causes stay quiet.
code: UE
cell: WM
persona: working_couple
secondary:
  - {id: early_access, role: secondary, expected: present, note: every UE record pays the pre-59.5 penalty}
p1:
  helpers:
    _age: {uniform_int: [45, 52]}
    _ret_age: {uniform_int: [50, 54]}
    _ss_off: {uniform: [0.0, 0.9]}
    _spouse_gap: {uniform_int: [0, 4]}
    _cb: {uniform: [0.78, 0.95]}            # career-average pay over a full 35-year record, share of today's
    _career: {expr: "_cb * min(1, (_ret_age - 20) / 35)"}   # zero years after separation lower the 35-year average
    _career2: {expr: "_cb * min(1, (_ret_age - _spouse_gap - 20) / 35)"}   # the younger spouse separates the same year
    _aime1: {expr: "min(salary * (1 - spouse_salary_share) * _career / 12, 15375)"}
    _aime2: {expr: "min(salary * spouse_salary_share * _career2 / 12, 15375)"}
    _pia1: {expr: "12 * (0.9 * min(_aime1, 1286) + 0.32 * max(0, min(_aime1, 7749) - 1286) + 0.15 * max(0, _aime1 - 7749))"}
    _pia2: {expr: "12 * (0.9 * min(_aime2, 1286) + 0.32 * max(0, min(_aime2, 7749) - 1286) + 0.15 * max(0, _aime2 - 7749))"}
    _spend: {uniform: [0.50, 0.66]}
    _sr: {uniform: [0.16, 0.22]}
    _tax_yrs: {uniform: [0.0, 0.6]}
    _roth_sh: {uniform: [0.0, 0.3]}
    _hsa_on: {choice: [0, 1]}
    _hsa_bal: {uniform: [2000, 15000]}
    _q: {uniform: [0.35, 0.85]}
    _g: {expr: "1.0270 if target_asset_mix == 3 else (1.0287 if target_asset_mix == 4 else (1.0301 if target_asset_mix == 5 else 1.0313))"}
    _v: {expr: "1 / _g"}
    _nw: {expr: "_ret_age - _age + 1"}
    _k: {expr: "55 - _ret_age"}
    _npen: {expr: "59 - _ret_age"}
    _nb: {expr: "66 - _ret_age"}
    _sn: {expr: "_g * (_g ** _nw - 1) / (_g - 1)"}
    _S: {expr: "expenses + health_expenses"}
    _dpen: {expr: "max((_S - 3220) / 0.8, (_S - 4360) / 0.78, (_S - 17660) / 0.68, (_S - 22532) / 0.66)"}
    _dmid: {expr: "max((_S - 3220) / 0.9, (_S - 4360) / 0.88, (_S - 17660) / 0.78, (_S - 22532) / 0.76)"}
    _dpost: {expr: "max(_S - ss_income, (_S - 0.915 * ss_income - 3550) / 0.9, (_S - 0.898 * ss_income - 4756) / 0.88, (_S - 0.813 * ss_income - 18386) / 0.78)"}
    _kpen: {expr: "_dpen / _S"}
    _kpost: {expr: "_dpost / max(1, _S - ss_income)"}
    _pv: {expr: "(_dpen * (1 - _v ** _npen) + _dmid * (1 - _v ** 7) * _v ** _npen + _dpost * (1 - _v ** 29) * _v ** _nb + 1.1 * spouse_salary_share * ss_income * (1 - _v ** _spouse_gap) * _v ** _nb) / (1 - _v)"}
    _C: {expr: "contribution_pre + match_percent * salary + contribution_hsa"}
    _F: {expr: "((_dpen + _C) * (1 - _v ** _k) + (_dpen - _dmid) * (1 - _v ** 4) * _v ** _k) / (1 - _v)"}
    _Gub: {expr: "_dpost * (1 - _v ** 20) * _v ** (75 - _ret_age) / (1 - _v)"}   # draws at 76-95
    _G: {expr: "_q * min(_F, _Gub)"}
    _other_f: {expr: "balance_taxable * _g ** _nw * _kpen + (balance_roth * _g ** _nw + balance_hsa * _g ** _nw + contribution_hsa * _sn) * _kpost + (contribution_pre + match_percent * salary) * _sn"}
  fields:
    retirement_year: {expr: "birth_year + _ret_age"}
    planning_year: {expr: "birth_year + 95"}
    birth_year: {expr: "2026 - _age"}
    spouse_birth_year: {expr: "birth_year + _spouse_gap"}
    ss_age: {expr: "67.0 + _ss_off"}
    state: {choice: [TX, FL, NV, WA, TN]}
    filing_status: {fixed: married}
    target_asset_mix: {uniform_int: [3, 6]}
    salary: {uniform: [100000, 250000]}
    salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
    spouse_salary_share: {uniform: [0.3, 0.5]}
    ss_income: {expr: "(_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2)"}  # own benefits at the claim factor, plus the spousal top-up (claims at 67+, so no reduction and no delayed credits on it)
    expenses: {expr: "_spend * salary - health_expenses"}
    health_expenses: {uniform: [12000, 20000]}
    balance_pre: {expr: "(_pv - _G - _other_f) / _g ** _nw"}
    basis_balance: {fixed: 0}
    contribution_pre: {expr: "min(pretax_limit(2026), max(match_percent * salary, (_sr - match_percent) * salary - contribution_hsa))"}
    balance_roth: {expr: "_roth_sh * salary"}
    contribution_roth: {fixed: 0}
    backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
    annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
    profit_share_percent: {fixed: 0}
    match_percent: {uniform: [0.02, 0.05]}
    balance_hsa: {expr: "_hsa_on * _hsa_bal"}
    contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
    balance_taxable: {expr: "_tax_yrs * (expenses + health_expenses)"}
    contributions_taxable: {fixed: 0}
    inherited_ira_balance: {fixed: 0}
    original_owner_birth_year: {fixed: null}
    original_owner_deceased_year: {fixed: null}
  constraints:
    - "retirement_year >= 2026"
    - "retirement_age() < 55"
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.80"
    - "spending_ratio() <= 0.78"
    - "valley_years() <= 2"
    - "magi_2026() <= 222000"
    - "balance_ratio() <= 1.8"              # realism: no more than a heavy saver could have built
    - "ss_income >= 0.30 * salary"          # realism: benefit in the usual band for the salary
  opportunities:
    - {scenario: underfunded_early_retirement, action: delay_retirement, years: [retirement_year + 1, birth_year + 55], note: 'work to 55, when the Rule of 55 lets the 401(k) pay out without the penalty'}
# UE-2-WM  underfunded_early_retirement, working couple, P2 marginal.
# The P1 couple (primary 45-52, household salary 100k-250k, separates at 50-54 with little
# taxable money, saves 16-22%, spends 50-66% of salary, both claim at 67) with the key dial,
# the funding gap at separation, moved to the line: the gap is only 0.05-0.65 years of
# spending, so the median path runs out in the plan's last few years, or just makes it.
# Working to 55 always closes the gap; whether the median path falls short is borderline.
#
# P2 sets the gap directly (_G = _gs * _S), far under _Gub, so the median path runs out
# at 88-94 if at all.
#
#
p2:
  set:
    _gs: {uniform: [0.05, 0.65]}          # funding gap at separation in years of spending: borderline
    _G: {expr: "_gs * _S"}
  opportunities:
    - {scenario: underfunded_early_retirement, action: delay_retirement, years: [retirement_year + 1, birth_year + 55], note: 'work to 55, when the Rule of 55 lets the 401(k) pay out without the penalty'}
# UE-3-WM  underfunded_early_retirement, working couple, P3 near miss.
# The P1 couple, balances solved exactly as in P1 for a separation at 50-54, but the
# household keeps working and separates when the primary is 55-56, just past the
# Rule-of-55 line: that is the UE fix (work to 55) plus at most one more year. 401(k) draws
# are penalty-free and the extra years close the funding gap, so the median path lasts.
# Saving, spending, balance and claiming stay as in P1, so no other cause fires.
#
#
#
# Expected co-fires: shortfall_risk still fires in about 55-70% of records (success median
# about 0.7) with no shortfall cause firing and no median-path shortfall; tax_torpedo and
# rmd_pressure are tax side tests. early_access does not fire (no penalized years).
p3:
  set:
    _sep: {uniform_int: [55, 56]}           # actual separation: just past the Rule-of-55 line
    _career: {expr: "_cb * min(1, (_sep - 20) / 35)"}   # zero years after separation lower the 35-year average
    _career2: {expr: "_cb * min(1, (_sep - _spouse_gap - 20) / 35)"}   # the younger spouse separates the same year
    retirement_year: {expr: "birth_year + _sep"}
  constraints:
    - "_ret_age >= _age"                   # same households as P1
    - "retirement_age() >= 55"             # near miss: the Rule of 55 makes 401(k) draws penalty-free
    - "savings_rate() >= 0.15"
    - "balance_ratio() >= 0.80"
    - "spending_ratio() <= 0.78"
    - "valley_years() <= 2"
    - "magi_2026() <= 222000"
    - "balance_ratio() <= 1.8"              # realism: no more than a heavy saver could have built
    - "ss_income >= 0.30 * salary"          # realism: benefit in the usual band for the salary
  secondary:
    - {id: median_shortfall, role: secondary, expected: absent}
```

---

## P7 composites

Three composites pair two shortfall causes in one record. Start from the claim's P1 block for the named cell above, then apply:

- `set`: helpers and fields to add or replace;
- `drop_constraints`: P1 constraints to remove, as written without the comment;
- `add_constraints`: constraints to add;
- `label`: both claims as primary, the interaction, both opportunities and the secondaries.

Both fixes must each halve the shortfall, which only happens in a narrow band, so the composites use closed-form sizing against mccheck_lite's median real return. That return is `_g`: 1.0270 at mix 3, 1.0287 at mix 4, 1.0301 at mix 5 and 1.0313 at mix 6. The composites are sensitive to the market assumptions, a stated limitation; each block's notes give how sensitive. Every composite is difficulty 2 with `expected_verdict: accepted`.

### LS-7-WS: low saving with a low balance

Years of low saving left the balance short, and the low rate keeps it from catching up. The LS fix contains LB's save-5% fix, so the band is set where LB also fires through its own lever, two more years of work.

```yaml
# LS-7-WS: working single, 35 to 50, who saves under 15% of pay (employer money included)
# AND holds under 75% of the age multiple. Years of low saving left the balance short, and
# the low rate keeps it from catching up (reinforcing). Spending stays inside the Fidelity
# line, Social Security is claimed right after retiring, and retirement is at 65 to 67, so
# ES, UB and UE stay quiet.
# Repair (verifier flag): the shortfall is held in the narrow band where LB fires through its
# OWN lever, two more years of work, and not only through "save 5% more" (which the LS fix
# always matches, since saving is at most 10%). Screen depletion at 88 to 92 (checker median
# path 87 to 94) is where working two more years alone halves the shortfall; at 84 to 87 it
# left 52-63%. Balance 0.50 to 0.72 of the multiple, spending 0.66 to 0.76 of salary and
# retirement at 65+ re-center the draws on that band. Mix 4 to 5, salary from $80k and
# guaranteed coverage at most 55% drop the low-salary, high-coverage corner where the checker
# path finds no shortfall and the tax torpedo rides along. A Roth balance of at most 1.5% of
# savings keeps bracket_usage quiet (a Roth pot that outlives the later depletion lets it fire).
# Ride-along tests are left to the checker on purpose (not in the label): shortfall_risk
# (fires with any median shortfall), and under ~5% each income_floor_gap, tax_torpedo, niit
# (unindexed threshold decades out), rmd_pressure and irmaa_cross.
claim: LS
partner: LB
cell: WS
set:
  _age: {uniform_int: [35, 50]}
  _ret_age: {uniform_int: [65, 67]}          # 65+ keeps the bridge at 0 years with a claim at 66+, and centers the depletion band
  _spend: {uniform: [0.66, 0.76]}           # total retirement spending / salary (ES line 0.80)
  _sr: {uniform: [0.06, 0.10]}              # total saving rate, match and HSA included (LS line 0.15)
  _bal: {uniform: [0.50, 0.72]}             # balance against the age multiple (LB line 0.75)
  _roth_sh: {uniform: [0.0, 0.015]}          # small Roth pot keeps bracket_usage quiet
  target_asset_mix: {uniform_int: [4, 5]}   # mix 3 ran out 2-4 years earlier on the checker path than the screen said
  salary: {uniform: [80000, 150000]}
  contribution_pre: {expr: "max(match_percent * salary, (_sr - match_percent) * salary - contribution_hsa)"}   # defers at least the matched share
  contribution_roth: {fixed: 0}
  annuity_ok: {fixed: false}             # keeps the income_floor_gap fix to the claiming delay
  match_percent: {uniform: [0.02, 0.035]}
  contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
drop_constraints:
  - balance_ratio() >= 0.80
  - contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))
  - median_depletion_year() <= birth_year + 90
add_constraints:
  - "savings_rate() <= 0.10"                # gap of 5+ points, so the LS fix is at least the LB 5% fix
  - "balance_ratio() < 0.75"                # LB cause
  - "guaranteed_coverage() <= 0.55"         # drops the high-coverage corner (no checker shortfall, torpedo)
  - "median_depletion_year() >= birth_year + 88"   # moderate: two more years of work alone halves the shortfall
  - "median_depletion_year() <= birth_year + 92"   # shortfall real on the median path
label:
  scenarios:
    - {id: low_savings_rate, role: primary, expected: present, strength: clear}
    - {id: low_balance, role: primary, expected: present, strength: clear}
    - {id: median_shortfall, role: secondary, expected: present}
    - {id: shortfall_risk, role: secondary, expected: present}
  opportunities:
    - scenario: low_savings_rate
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [6000, 9000]
      note: to a 15% savings rate, employer money included
    - {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years}
  interactions:
    - {a: low_savings_rate, b: low_balance, type: reinforcing}
```

### ES-7-PS: elevated spending with an underfunded bridge

A pre-retiree who stops work at 55 to 57 and claims at 70 spends just over the Fidelity line through a 12 to 14 year bridge. Cutting spending or working longer each halve the shortfall. The cell is narrow: salary $70k to $90k, mix 5 to 6, saving 22% to 27%, with IRMAA and coverage guards.

```yaml
# P7 composite: elevated spending (primary) + underfunded Social Security bridge (partner).
# Pre-retiree single, 55 to 57 in 2026, last working year 2026 or 2027 (retirement_age 55 to 57),
# claiming at 70: a 12 to 14 year bridge. Retirement spending is about 95-100% of salary, and
# savings must cover 45.5-47.5% of salary once Social Security starts. Savings (the 2026 balance
# plus 22-27% saving a year) are sized at the mix's median real return so that the median path
# runs out 3 or 4 years after the claim (age 73 to 74), one to two years inside UB's
# claim_year() + 5 window. Each fix works alone: cutting spending to 80% of salary, or working
# 3 more years.
# Why this band: UB's fix has to halve a shortfall of 45%+ of salary a year that runs for about
# 22 years after depletion. Three extra working years only do that when their gain compounds
# for a long time, so retirement is early (55-57) and saving is high. _kk shifts the funding
# by bridge length so every bridge length sits mid-band. In mccheck_lite both tests fire at its
# median return and with that return shifted +/-0.25 points; at +/-0.5 points about 80-90% still fire.
# UB's other fix (claiming at 62, at retirement) makes the shortfall worse in every draw, because
# spending is about twice the benefit.
# Scope (state in the label's assumptions): salary 70-90k of the persona's 70-180k (only lower
# salaries give Social Security the share of pay that ES, the income-floor rule and the IRMAA
# rule all need); ages 55-57 of 55-63; retires within 1 to 2 years; mix 5-6 of 3-6; claim fixed at 70.
# Other claims kept quiet: LS, LB and UE by construction (saving >= 22%, balance about 1.5-1.9x the
# age multiple, retirement_age >= 55); income_floor_gap (coverage >= 0.51); irmaa_cross (screen MAGI
# 10k+ from the tier at 63+); income_valley (valley_years <= 2); bracket_usage (Roth only 6-12% of
# savings; a 30% Roth share makes it fire); earnings_test (claims after the last working year);
# hsa_gap (HSA empty or full); roth_phaseout (MAGI far below). tax_torpedo rides along in under 1%
# of draws (age 57, 12-year bridge, exactly 3 torpedo years around the claim); leave it to the checker.
claim: ES
partner: UB
cell: PS
set:
  _age: {uniform_int: [55, 57]}  # age in 2026
  _ret_in: {choice: [0, 1], weights: [0.7, 0.3]}  # years after 2026 of the last working year
  _aime: {expr: "min(_career * salary / 12, 15375)"}  # monthly, capped at the 2026 wage base of 184,500
  _pia1: {expr: "0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749)"}  # monthly PIA, 2026 bend points 1,286 / 7,749
  _need: {uniform: [0.455, 0.475]}  # ES DIAL: (spending - Social Security) / salary, just over the 0.45 line
  _save: {uniform: [0.22, 0.27]}  # total saving rate, match and HSA included (healthy: >= 0.15)
  _roth_c: {uniform: [0.0, 0.3]}  # Roth share of employee deferrals
  _k: {uniform: [2.5, 2.85]}  # UB DIAL: post-claim years the savings fund at a 13-year bridge (median path runs out 3-4 years after the claim)
  _kk: {expr: "_k - 0.3 * (_L - 13)"}  # bridge-length adjustment: longer bridges are more sensitive to returns, so they get less margin
  _tax_sh: {uniform: [0.04, 0.12]}  # taxable share of savings (keeps valley_years() <= 2)
  _roth_sh: {uniform: [0.06, 0.12]}  # Roth share of savings (more makes bracket_usage fire)
  _g: {expr: "0.0313 + 0.0012 * (target_asset_mix - 6)"}  # median real return of the mix, placeholder market set (light checker)
  _W: {expr: "retirement_year - 2025"}  # working years from 2026
  _L: {expr: "bridge_years()"}
  _spend: {expr: "expenses + health_expenses"}
  _ti1: {expr: "1.12 * _spend - 16100"}  # bridge year: pre-tax draw less the standard deduction
  _D1: {expr: "_spend + (0.10 * min(max(_ti1, 0), 12400) + 0.12 * max(0, min(_ti1, 50400) - 12400) + 0.22 * max(0, min(_ti1, 105700) - 50400) + 0.24 * max(0, _ti1 - 105700))"}
  _ti2: {expr: "1.2 * (_spend - ss_income) + 0.85 * ss_income - 18150"}  # claimed year: draw plus taxable benefits
  _D2: {expr: "_spend - ss_income + (0.10 * min(max(_ti2, 0), 12400) + 0.12 * max(0, min(_ti2, 50400) - 12400) + 0.22 * max(0, min(_ti2, 105700) - 50400) + 0.24 * max(0, _ti2 - 105700))"}
  _P: {expr: "_D1 * (1 - (1 + _g) ** (-_L)) / (1 - 1 / (1 + _g)) + _D2 * (1 - (1 + _g) ** (-_kk)) / (1 - 1 / (1 + _g)) * (1 + _g) ** (-_L)"}  # value needed at retirement: the bridge plus _kk claimed years
  _B0: {expr: "max(0, (_P - _save * salary * (1 + _g) * ((1 + _g) ** _W - 1) / _g) / (1 + _g) ** _W)"}  # 2026 savings, net of the saving still to come
  retirement_year: {expr: "2026 + _ret_in"}  # last working year
  ss_age: {fixed: 70.0}
  target_asset_mix: {uniform_int: [5, 6]}
  salary: {uniform: [70000, 90000]}
  expenses: {expr: "ss_income + _need * salary - health_expenses"}
  balance_pre: {expr: "(1 - _tax_sh - _roth_sh) * _B0 - balance_hsa"}
  contribution_pre: {expr: "(_save - match_percent) * salary - contribution_hsa - contribution_roth"}
  balance_roth: {expr: "_roth_sh * _B0"}
  contribution_roth: {expr: "_roth_c * ((_save - match_percent) * salary - contribution_hsa)"}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  balance_hsa: {expr: "_hsa_on * 0.02 * _B0"}
  balance_taxable: {expr: "_tax_sh * _B0"}
drop_constraints:
  - savings_need_ratio() >= 0.55
  - balance_ratio() >= 0.8
  - bridge_years() <= 2
  - retirement_year >= 2026 and retirement_year <= 2031
  - magi_2026() <= 140000
add_constraints:
  - "bridge_years() >= 12"
  - "balance_ratio() >= 0.80"
  - "guaranteed_coverage() >= 0.51"  # income_floor_gap avoid rule (>= 0.50), with a small margin
  - "magi_2026() <= 113000"  # roth_phaseout avoid rule
  - "spending_ratio() <= 1.0"
  - "ss_income / claim_factor(ss_age) <= 0.45 * salary"
  - "ss_income / claim_factor(ss_age) >= 0.30 * salary"
  - "abs(rmd_year_magi() - 109000) >= 10000"  # irmaa_cross avoid rule, RMD year
  - "min(abs(est_magi(birth_year + 63) - 109000), abs(est_magi(birth_year + 64) - 109000), abs(est_magi(birth_year + 65) - 109000), abs(est_magi(birth_year + 66) - 109000), abs(est_magi(birth_year + 67) - 109000), abs(est_magi(birth_year + 68) - 109000), abs(est_magi(birth_year + 69) - 109000), abs(est_magi(birth_year + 70) - 109000), abs(est_magi(birth_year + 71) - 109000), abs(est_magi(birth_year + 72) - 109000), abs(est_magi(birth_year + 73) - 109000), abs(est_magi(birth_year + 74) - 109000), abs(est_magi(birth_year + 75) - 109000), abs(est_magi(birth_year + 76) - 109000), abs(est_magi(birth_year + 77) - 109000), abs(est_magi(birth_year + 78) - 109000), abs(est_magi(birth_year + 79) - 109000), abs(est_magi(birth_year + 80) - 109000), abs(est_magi(birth_year + 81) - 109000), abs(est_magi(birth_year + 82) - 109000), abs(est_magi(birth_year + 83) - 109000), abs(est_magi(birth_year + 84) - 109000), abs(est_magi(birth_year + 85) - 109000), abs(est_magi(birth_year + 86) - 109000), abs(est_magi(birth_year + 87) - 109000), abs(est_magi(birth_year + 88) - 109000), abs(est_magi(birth_year + 89) - 109000), abs(est_magi(birth_year + 90) - 109000), abs(est_magi(birth_year + 91) - 109000), abs(est_magi(birth_year + 92) - 109000), abs(est_magi(birth_year + 93) - 109000), abs(est_magi(birth_year + 94) - 109000), abs(est_magi(birth_year + 95) - 109000)) >= 10000"  # irmaa_cross avoid rule: est_magi 10k+ from the first single tier at every age 63 to 95
label:
  scenarios:
    - {id: elevated_spending, role: primary, expected: present, strength: clear}
    - {id: underfunded_bridge, role: primary, expected: present, strength: clear}
    - {id: median_shortfall, role: secondary, expected: present}
    - {id: shortfall_risk, role: secondary, expected: present}
  opportunities:
    - scenario: elevated_spending
      action: reduce_spending
      years:
      - retirement_year + 1
      - planning_year
      size_per_year: [12000, 15000]
      note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
    - {scenario: underfunded_bridge, action: delay_retirement, years: [retirement_year + 1, retirement_year + 3], note: up to three years; claiming at retirement instead makes the shortfall worse}
  interactions:
    - {a: elevated_spending, b: underfunded_bridge, type: reinforcing}
```

### UE-7-WS: early retirement with low saving

A worker leaving at 51 to 54 who saves 9% to 12.5%. Working to 55 and saving 15% each halve the shortfall. The balance is solved from a gap target, with a realism check that past saving ran 1.0 to 1.8 times today's rate. The joint rate falls to about 55% if the median return drops 0.2 points.

```yaml
# UE-7-WS: working single, 45 to 52 in 2026, who separates at 51 to 54 (so the Rule of 55 does
# not apply) with under a year of spending in taxable money, AND saves 9% to 12.5% of pay
# (employer match and the HSA included), under the 15% line. Pre-tax draws from separation
# to 59 carry the 10% penalty, and the low saving rate leaves too little outside the 401(k)
# to bridge those years (reinforcing). Social Security is claimed at 67, after the last
# working year.
#
# Realism: the balance is one an earlier, higher saving rate explains. Reaching today's
# salary multiple from age 25 at the checker's median real return takes a past saving rate
# 1.0 to 1.8 times today's (_rho): a household that was on the Fidelity track
# (balance_ratio() >= 0.80) and has recently cut its saving. Retirement spending is lean,
# 42% to 58% of salary (expenses of $30,000 or more), which is what an on-track balance can
# almost carry from a separation at 51 to 54. Social Security at full retirement age is at
# least 30% of salary. There is no Roth money, so no year has $5,000 of Roth or taxable
# money to swap for pre-tax draws above a bracket top, and bracket_usage stays quiet.
#
# The size of the shortfall is set by construction: balance_pre is solved so that the
# funding gap at the first retired year (present value of the gross pre-tax draws, less
# every other asset at its pre-tax equivalent) equals _gap = _q times the present value of
# the LS fix (saving up to 15% of salary until separation), plus 0.03 years of spending to
# offset the formula's median overstatement. Penalized and mid-60s draws use the single
# 12/22/24% brackets; the post-claim draw solves the tax with the Publication 915 worksheet
# (thresholds deflated to age 77) in three fixed-point steps. In mccheck_lite the true gap
# lands within about +/-0.1 _leff of the design, inside the band (0, about 1.8 _leff) where
# both fixes (saving up to 15%, or working to 55) at least halve the median-path shortfall.
#
# Quiet causes: ES by spending_ratio() <= 0.58; LB by balance_ratio() >= 0.80; UB (bridge
# of 12 to 16 years) by its timing gate: the assets left after the gap cover every draw
# through age 77 (claim_year() + 10) with a 3% cushion, so the median path runs out at 81
# or later, and the screen projection must also last past claim_year() + 5.
claim: UE
partner: LS
cell: WS
set:
  _ret_age: {uniform_int: [51, 54]}         # last year with wages at 51 to 54: no Rule of 55
  _career: {uniform: [0.75, 0.92]}          # career-average earnings against today's pay (early exit)
  _spend: {uniform: [0.42, 0.58]}           # total retirement spending / salary (ES line 0.80)
  _sr: {uniform: [0.09, 0.125]}             # target saving rate before the HSA floor (LS line 0.15)
  _q: {uniform: [0.5, 1.45]}                # designed funding gap at separation / PV of the LS fix
  # gross pre-tax draw after claiming: tax fixed point with the Publication 915 worksheet,
  # thresholds deflated to age 77, deduction 16,100 + 2,050 at 65+
  _dfl: {expr: "1.025 ** (2026 - birth_year - 77)"}
  _d0: {expr: "max(0, _S - ss_income)"}
  _t1: {expr: "max(0, _d0 + min(0.85 * ss_income, 0.85 * max(0, _d0 + 0.5 * ss_income - 34000 * _dfl) + min(0.5 * ss_income, 0.5 * max(0, min(_d0 + 0.5 * ss_income, 34000 * _dfl) - 25000 * _dfl))) - 18150)"}
  _d1: {expr: "max(0, _S - ss_income + 0.10 * min(_t1, 12400) + 0.12 * max(0, min(_t1, 50400) - 12400) + 0.22 * max(0, min(_t1, 105700) - 50400) + 0.24 * max(0, _t1 - 105700))"}
  _t2: {expr: "max(0, _d1 + min(0.85 * ss_income, 0.85 * max(0, _d1 + 0.5 * ss_income - 34000 * _dfl) + min(0.5 * ss_income, 0.5 * max(0, min(_d1 + 0.5 * ss_income, 34000 * _dfl) - 25000 * _dfl))) - 18150)"}
  _d2: {expr: "max(0, _S - ss_income + 0.10 * min(_t2, 12400) + 0.12 * max(0, min(_t2, 50400) - 12400) + 0.22 * max(0, min(_t2, 105700) - 50400) + 0.24 * max(0, _t2 - 105700))"}
  _t3: {expr: "max(0, _d2 + min(0.85 * ss_income, 0.85 * max(0, _d2 + 0.5 * ss_income - 34000 * _dfl) + min(0.5 * ss_income, 0.5 * max(0, min(_d2 + 0.5 * ss_income, 34000 * _dfl) - 25000 * _dfl))) - 18150)"}
  _dpost: {expr: "max(0, _S - ss_income + 0.10 * min(_t3, 12400) + 0.12 * max(0, min(_t3, 50400) - 12400) + 0.22 * max(0, min(_t3, 105700) - 50400) + 0.24 * max(0, _t3 - 105700))"}
  _pv: {expr: "(_dpen * (1 - _g ** (-_npen)) + _dmid * (1 - _g ** (-7)) * _g ** (-_npen) + _dpost * (1 - _g ** (-29)) * _g ** (-_nb)) / (1 - 1 / _g)"}
  _pv77: {expr: "(_dpen * (1 - _g ** (-_npen)) + _dmid * (1 - _g ** (-7)) * _g ** (-_npen) + _dpost * (1 - _g ** (-11)) * _g ** (-_nb)) / (1 - 1 / _g)"}   # draws through age 77
  _leff: {expr: "max(0, 0.15 - savings_rate()) * salary * _sn * _kpen"}
  _gap: {expr: "_q * _leff + 0.03 * _S"}
  # past saving rate that reaches today's multiple from age 25, against today's rate
  _H: {expr: "(_g ** (_age - 25) - 1) / (_g - 1)"}
  _rho: {expr: "salary_multiple() / _H / max(0.01, savings_rate())"}
  salary: {uniform: [70000, 150000]}
  balance_pre: {expr: "(_pv - _gap - _other_f) / _g ** _nw"}
  contribution_pre: {expr: "max(match_percent * salary, (_sr - match_percent) * salary - contribution_hsa)"}   # defers at least the matched share
  balance_roth: {fixed: 0}                  # no Roth money: keeps bracket_usage quiet
  annuity_ok: {fixed: false}                # keeps the income_floor_gap fix to the claiming delay
  match_percent: {uniform: [0.01, 0.03]}
drop_constraints:
  - savings_rate() >= 0.15
  - balance_ratio() <= 1.8
  - ss_income >= 0.30 * salary
add_constraints:
  - "retirement_year - 2025 >= 3"           # three or more working years, so the LS fix has room
  - "savings_rate() < 0.15"                 # LS cause
  - "balance_pre >= 20000"
  - "_rho >= 1.0"                           # balance explained by past saving at 1.0x to 1.8x today's rate
  - "_rho <= 1.8"
  - "expenses >= 30000"
  - "ss_income / claim_factor(ss_age) >= 0.30 * salary"   # benefit at 67 within the rough guide
  - "_pv - _gap >= 1.03 * _pv77"            # UB quiet: the money lasts through age 77 on the checker's path
  - "median_depletion_year() > claim_year() + 5"   # UB quiet on the screen projection too
label:
  scenarios:
    - {id: underfunded_early_retirement, role: primary, expected: present, strength: clear}
    - {id: low_savings_rate, role: primary, expected: present, strength: clear}
    - {id: median_shortfall, role: secondary, expected: present}
    - {id: shortfall_risk, role: secondary, expected: present}
    - {id: early_access, role: secondary, expected: present, note: every UE record pays the pre-59.5 penalty}
  opportunities:
    - {scenario: underfunded_early_retirement, action: delay_retirement, years: [retirement_year + 1, birth_year + 55], note: 'work to 55, when the Rule of 55 lets the 401(k) pay out without the penalty'}
    - scenario: low_savings_rate
      action: raise_savings
      years: [2026, retirement_year]
      size_per_year: [3000, 6000]
      note: to a 15% savings rate, employer money included
  interactions:
    - {a: underfunded_early_retirement, b: low_savings_rate, type: reinforcing}
```
