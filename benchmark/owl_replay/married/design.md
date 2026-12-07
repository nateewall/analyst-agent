# Married support for the replay: design

Written 2026-12-07. Revised the same day after an adversarial review of 32 issues; every issue was checked against the source, and the outcome of each is in the "Review log" at the end.

This is a design only. Nothing has been built. I edited nothing under `replay_scope/broad`, `integrate/` or the repo. The revision ran no Owl solve. It uses two married solves that already exist, both of IV-1_r3:

- the sibling probe `map/probe_plan.json` (mapping M1);
- the reviewer's probe `map/rv_rule_probe.json` (M1 and the survivor arm S2, one `core.solve` each, with V0 replayed on the plan's own rates).

The design builds on three read-only notes in `married/map/`:

- `married_specs.md`: the 12 specs, the draws and the first pilot choice;
- `owl_married.md`: Owl's two-person model;
- `replay_single_assumptions.md`: every single-person assumption in the replay.

The numbers on the 96 married draws come from `married_draws.json` and `probe_ss.json`.

Path shorthands:

- `B/` = `replay_scope/broad/`
- `owl/` = `integrate/.venv/lib/python3.13/site-packages/owlplanner/`
- `adapter/` = `integrate/src/analyst_agent/engines/owl/`
- `map/` = `replay_scope/married/map/`
- `mcc/` = `integrate/benchmark/mccheck_lite/`

Code state (md5). I checked it again at revision time and it was unchanged:

| File | md5 |
|---|---|
| `B/rules/rules.py` | b44e59ae8ccfa16cc270aa084961bb2c |
| `B/rules/replay_base.py` | 6d70b777e6d127ad848b8ade92715c14 |
| `B/run/grid.py` | 76c473108e5cf6f270b6c36d24c8acb1 |

The top-up work may still change `rules.py` and `grid.py`. The build copies them only after that work ends, and records the md5 at copy time.

## Bottom line

1. **Mapping M1 gives one account holder.** All money goes on person 1 (p1), and both people live to the end of the plan. The record does not split accounts between spouses, and no one dies in it. Owl then builds a two-person plan in which p2's balance, withdrawal, conversion and deposit rows are all exactly zero:
   - all money on p1;
   - `spousal_surplus_deposit_fraction` = 0;
   - equal horizons, so `n_d = N_n` (`owl/plan.py:518-525`).

   Both IV-1_r3 solves confirm it (`map/probe_plan.json`: `p2_max_abs_w/x/d/balance` = 0; `map/rv_rule_probe.json`, M1: p2's totals 0). What changes from a single-person plan is data only:
   - joint (MFJ) tax and IRMAA tables;
   - two Medicare premiums;
   - two Social Security streams;
   - a spousal top-up that the mapping has to neutralise.
2. **For the 12 record specs, no rule change is structurally needed.** The married change is to `replay_base.params_from_plan`. It moves from "person 0" reads to "holder" reads plus household sums (Tier 1, B.1), plus about 25 lines of plumbing. Supporting couples needs no edit to `rule_variant`, `replay_v` or `Year`. The reviewer's probe backs this: V0 on IV-1_r3's own rates funds the need every year, with heirs within +0.0074% of Owl's (M1) and +0.0073% (S2).
3. **Whether a refinement helps is tested, not assumed.** Three on/off variants run on single and married households alike: VM1 (bracket-edge income cap), VM4 (IRMAA guard) and VM5 (V7 with Roth last). Two more run only where two people hold money (VM2, VM3), and one only where a spouse dies (VS1). These variants do add flag-guarded branches to `rule_variant`. B.3 lists every edit.
4. **The single path stays bit-identical.** The N_i = 1 branch of `params_from_plan` is the current code. Every new branch is off for V0-V7. Checks E1 and E6 prove both on single cells, after the variant code has landed.
5. **Roth retainer.** At every age, Owl keeps a Roth floor equal to the last four years' conversions, grown at the account's returns (`owl/plan.py:3229-3295`). Neither the single nor the married replay models it. M1 plans convert at the cap often (IV-1_r3 converts in 32 years and hits the $100k cap in 21), so the floor can be $400k or more. A tracking counter (`roth_retainer_breach`) measures how often the replay draws below it, for singles and couples. "Rule funds, Owl fails" paths are reported for every variant.
6. **The survivor phase works in Tier 1 for one holder at a time.** Tier 1 handles a first death when the money moves from one holder to the other at the death year. The survivor arm S2 (p1 dies at 85) needs one device: a $1 pre-tax token on p2, because Owl writes RMD rows only for a person with starting pre-tax (`owl/plan.py:3084-3093`).
7. **Tier 2 is only for the two-person vcases.** It is a separate `rules2.py` with per-person state and the whole V0-V7 rule generalised to two people (B.4). The vcases couples need it, because both spouses hold money and unequal horizons bring deaths. The record specs do not.
8. **Pilot: IV-1 and BU-4, draws r0-r7, 16 records.** BU-4 is added because IV-1's single twin (IV-4) almost never has rule failures. The pilot also includes:
   - a paired single version of the same 16 records;
   - VM1/VM4/VM5 on the 52 single cases, which reuses the stored single truth;
   - the survivor arms.

   The pilot takes about 4.5-5 h wall on 4 workers, and the full married grid about 7-9.5 h more (F.6, F.7).
9. **Main risks:**
   - Social Security gap years (the record's split against Owl's automatic spousal top-up);
   - a pre-65 Medicare gap twice the single one;
   - SR specs probably infeasible at the need;
   - the household $100k conversion cap binding often;
   - Owl's loop noise on couples;
   - the Roth retainer;
   - the date: the setup cache is keyed by the full date, and Owl reads the year (G.1).

---

## A. From the record to Owl's married PlanDocument

### A.1 What a married record says

From `married_specs.md` section 1, with the sources it cites:

- Money is household totals. p1 owns `balance_pre`, and RMDs come from p1's pre-tax only (`mcc/project.py:170`).
- Each person claims Social Security at `ss_age`, in their own year: `floor(birth + ss_age)` (`mcc/project.py:95`). The household benefit `ss_income` splits (1 - s) to p1 and s to p2, with s = `spouse_salary_share` (`mcc/project.py:91-94`).
- The record's claim factor is a ratio, `claim_factor(claim_age, b1) / claim_factor(ss_age, b1)` (`mcc/project.py:89-90`). It is exactly 1 unless `Options.claim_age` overrides the age, which only the record's own signature tests do. So in the record's projection `ss_base = ss_income`, and the replay never meets the factor.
- `planning_year = birth_year + 95` in all 96 draws (`married_draws.json`, `derived.p1_age_last_year` = 95). Neither person dies, and the filing status is MFJ throughout.
- Contributions, basis and inherited IRA are all 0, and everyone is retired by 2026.

### A.2 Mapping M1

The married converter is a new `married/cases/convert_married.py`. It reuses these parts of the single converter (`B/cases/convert.py:75-208`): `mapping`, `record_to_doc`, `snap_age`, `ss_factor` and `medicare_base_annual`. It changes only the rows below. Everything else is the same as the single converter:

- rates, and the heirs' rate of 30%;
- maxBequest;
- a flat profile;
- the allocation from `target_asset_mix`;
- `interpolation_method` linear;
- `XMAX_K` = 100.

| Owl input | Married value | Why |
|---|---|---|
| `names`, `sexes` | `["Client", "Spouse"]`, `["M", "F"]` | Sex is stored only. Owl uses SSA tables only for stochastic longevity, which is not used here. |
| `date_of_birth` | `{birth_year}-01-15`, `{spouse_birth_year}-01-15` | Same convention as the single converter (`convert.py:61`). It avoids Owl's born-on-the-1st rule (`owl/socialsecurity.py:92-100`). |
| `life_expectancy` | `[planning_year - birth_year, planning_year - spouse_birth_year]` | Both horizons end in `planning_year`, so `horizons` are equal. That gives `n_d = N_n`, `i_d = 0`, `i_s = -1` (`owl/plan.py:504`, `518-525`). There is then no death and no survivor phase. Filing is MFJ every year (`owl/tax_federal.py:1169-1177`), with the joint IRMAA table every year (`owl/tax_federal.py:350-364`). The record has no death. |
| taxable / pre-tax / Roth / HSA balances | `[x, 0.0]` for each account: all on p1 | See A.3. |
| `spousal_surplus_deposit_fraction` (eta) | `0.0`, never "optimize" | Every surplus deposit goes to p1's taxable account (`owl/plan.py:3796-3800`: `fac1 = 1 - eta` for i = 0, `eta` for i = 1). Owl's default for two people is 0.5 (`owl/plan.py:542`), which would put money on p2. |
| `surviving_spouse_spending_percent` (chi) | 100 | Not used while `n_d = N_n` (`owl/spending.py:57-58`). It is set explicitly, so that the survivor arms (C.4) change only one field. |
| beneficiary fractions (phi) | Owl default `[1, 1, 1, 1]` (`owl/plan.py:544`) | The replay refuses phi < 1 (A.6). |
| `social_security_pia_amounts` | option B, see A.4 | Neutralises Owl's automatic spousal top-up. |
| `social_security_ages` | `[snap(ss_age), snap(ss_age)]` | Each person claims at the record's age in their own year, as in `mcc/project.py:95`. Owl holds these ages in the plan and on paths: `withSSAges` defaults to "fixed" (`owl/plan.py:4118`, `4123-4124`, `5633`), and the adapter drops the `withSSAges: None` it passes on paths before the solve (`adapter/core.py:159-162`, `337`, `340`). |
| `asset_allocation.generic` | `[[alloc, alloc], [alloc, alloc]]` | Same constant allocation for both people. A constant pair gives the same alpha whatever the horizon, so the holder's alpha is the household's (B.1). |
| `netSpending` | `expenses + health - 2·B0` | B0 = $2,434.80, one person's base Part B + D premium (`convert.py:75-80`; `owl/tax_federal.py:55-77`). Owl adds both premiums from 65 (`M_n`), so the record's health spending already carries two of them. |
| `other_medical_expenses` | `max(0, health - 2·B0)` | Feeds the HSA medical cap (`owl/plan.py:3524-3536`), as in the single converter, here with 2·B0. |
| `maxRothConversion` | 100 ($k) | Owl caps each person (`owl/plan.py:3409-3418`). Under M1 only p1 holds pre-tax, so this is a household cap of $100k, the same meaning it has for singles. Optional plan sensitivity: about 167 ($100k / 0.6, scaled with wealth), base scenario, optimized plan only (F.4). |

### A.3 Why putting every account on p1 is safe

| Account | Why |
|---|---|
| Pre-tax | The record says p1 owns it, and RMDs come from p1 only (`mcc/project.py:170`). |
| Taxable | With equal allocations and no death, p1's and p2's taxable accounts are interchangeable in the LP. Any split is degenerate, and one holder removes the degeneracy. With eta = 0, deposits stay on p1. |
| Roth | A conversion lands in the converter's own Roth (`owl/plan.py:3840-3843`: `x[i]` enters `b[i, 2]` with `xnet`). Owl has two kinds of Roth rows. **Early-withdrawal rows** (`owl/plan.py:3297-3330`) run only for `n < min(n595[i], n_d, horizons[i])` (`3322`). p1 is at least 59½ in every married draw (60 to 62 in 2026 for IV-1, 67 to 70 for BU-4), so they never bind for p1. **Maturation rows** (`owl/plan.py:3229-3295`) apply at every age, after 59½ too (docstring `3243-3247`; the loop at `3263` has no age test). They are always added (`3043`). Each year they keep `b[i,2,n] - w[i,2,n]` at or above the conversions of the last four years, grown at the account's returns. That floor binds for p1 under M1. The replay does not enforce it, for singles or couples; it counts it (`roth_retainer_breach`, B.5; risk G.1.10). |
| HSA | The cap is on household HSA withdrawals (`owl/plan.py:3524-3536`). |

What it costs: in Owl, a couple that split its pre-tax could convert $100k per person. M1 keeps $100k for the household. This is a modelling choice, flagged in G, with a sensitivity in F.4.

### A.4 Social Security: option B

Owl pays each person their own benefit plus an automatic spousal top-up, `max(0, 0.5·PIA_j - PIA_i)` (`owl/socialsecurity.py:277`, applied at `781-788`). There is no switch to turn the top-up off. Taken literally, the record's split ("option A", own PIAs from (1 - s) and s) makes Owl overpay whenever s is small. For IV-1_r3 (s = 0.075), the lifetime overpay is +28.3% of the record's Social Security (`map/probe_ss.json`).

Option B (`map/probe_ss.py`):

- `s_owl = max(s, s*)`. Here s* = k / (1 + k) is the smallest p2 share at these claim ages that Owl pays with no top-up, and `k = 0.5·fsp2·f2 / (f1·(fsp2 + max(0, f2 - 1)))`.
- `PIA1 = round((1 - s_owl)·SS / 12 / f1)`
- `PIA2 = ceil(s_owl·SS / 12 / f2)`

Once both have claimed, the household total matches the record to within 0.05% a year: at most 0.021% for IV-1, and -0.009% to +0.046% across the 96 draws (`probe_ss.json`, `B.diff_pct_of_ss_both_claimed`). The gap sits in the years when p1 has claimed and p2 has not. There Owl pays p1 only `(1 - s_owl)·SS`, while the record pays `(1 - s)·SS`.

IV-1 and BU-4 draws (`probe_ss.json`, `married_draws.json`). In the IV-1 rows, "Common" is the part of the gap the single mapping also has (claim-year timing and PIA rounding), and "Married part" comes from the split. Pre-65 years are counted from 2026.

| Draw | FR | s | s* | Pre-65 years p1/p2 | Years p1 claimed, p2 not | Common | Married part | Option B total | Largest one-year gap |
|---|---|---|---|---|---|---|---|---|---|
| IV-1_r0 | 0.59 | 0.015 | 0.301 | 3/3 | 0 | -0.31% | +0.02% | -0.29% | $4,816 |
| IV-1_r1 | 0.17 | 0.468 | 0.287 | 5/8 | 3 | -0.34% | +0.02% | -0.32% | $3,921 |
| IV-1_r2 | 0.69 | 0.245 | 0.287 | 4/5 | 1 | -0.32% | -0.16% | -0.48% | $6,633 |
| IV-1_r3 | 0.04 | 0.075 | 0.287 | 3/4 | 1 | -0.31% | -0.82% | -1.13% | $26,917 |
| IV-1_r4 | 0.52 | 0.047 | 0.287 | 3/7 | 4 | -0.33% | -3.72% | -4.04% | $26,395 |
| IV-1_r5 | 0.56 | 0.443 | 0.287 | 4/7 | 3 | -0.34% | +0.02% | -0.33% | $4,169 |
| IV-1_r6 | 0.43 | 0.497 | 0.287 | 5/7 | 2 | -0.34% | +0.02% | -0.32% | $3,514 |
| IV-1_r7 | 0.36 | 0.280 | 0.287 | 3/3 | 0 | -0.32% | 0.00% | -0.32% | $8,281 |

BU-4 has s = 0 in every draw, so s_owl = s* (0.326 to 0.333). Its married-part gap is about 0 in r0, r3, r6 and r7: both spouses had claimed before 2026. It is -4.26%, -4.27%, -3.42% and -1.86% of lifetime record SS in r1, r2, r4 and r5, which have 3, 3, 2 and 1 years with p1 claimed and p2 not (`married_draws.json`, `derived.years_p1_claimed_p2_not`; `probe_ss.json`, `B.married_part_pct_of_record`).

Married-part gap by spec, min / median / max, % of lifetime record SS:

| Spec | min | median | max |
|---|---|---|---|
| BR-7 | -0.37 | 0 | 0.02 |
| BU-4 | -4.26 | -0.93 | 0.01 |
| IV-1 | -3.72 | 0.01 | 0.02 |
| IV-2 | -4.04 | 0 | 0 |
| IV-3 | -3.89 | -0.22 | 0.02 |
| IV-5 | -1.96 | -0.48 | 0.03 |
| IV-7 | -2.88 | -0.70 | 0.02 |
| SR-1 | -4.17 | -1.43 | 0 |
| SR-2 | -1.67 | -0.19 | 0 |
| SR-3 | -3.53 | -0.22 | 0.03 |
| SR-5 | -2.81 | -0.11 | 0.02 |
| SR-7 | -0.97 | -0.05 | 0.02 |

Why option B:

- Owl never pays more than the record, apart from rounding of at most +0.03%.
- A gap of a few percent in a few early years is visible and is reported per record. A +28% overpay would change whether the household can fund its need at all.
- Option B applies the same mapping to the plan and to the replay, so the replay-versus-Owl comparison is unaffected either way. Only the link to the record shifts.

### A.5 Spending, Medicare and the pre-65 gap

`netSpending = expenses + health - 2·B0`. This is the single convention (`convert.py:154-155`) doubled: Owl adds each person's premium from that person's own 65th-birthday month (`M_n`, `owl/tax_federal.py:397-434`).

Before 65, the plan funds less than the record's total spending: 2·B0 less while both are under 65, and B0 less while one is. In year 0 that is $4,870, or 3.7% to 5.1% of the record's expenses plus health for IV-1. The single converter had half that gap. IV-1 has 3 to 8 pre-65 years per person (A.4 table). BU-4's p1 is 67-70, so only p2 can have pre-65 years. The converter stores `pre_medicare_years` for each person, and the analysis reports the gap as a known mapping offset.

In the IV-1_r3 solve, `M_n` = 0, 0, 0, $2,645, $5,438, ... (`probe_plan.json`): p1 is covered from 2029 and p2 from 2030.

### A.6 What is refused, and why

**Refused by the converter** (`ConvertRefused`, before any solve):

- Every single refusal except "married" (`B/cases/convert.py:98-129`, minus 103-104):
  - a data gap;
  - still working in 2026;
  - contributions;
  - an inherited IRA;
  - basis in the pre-tax account;
  - a claim age outside 62 to 70;
  - an asset mix outside 2 to 7;
  - an unknown state;
  - a past planning year;
  - negative money.

  None of the 96 married draws trips any of these (`married_specs.md` section 3).
- New for couples:
  - an inconsistent record: married with no `spouse_birth_year`, or single with one;
  - `spouse_salary_share` null or outside [0, 1].

**Refused by the replay** (`Unsupported`, at `params_from_plan`, after Owl has solved the plan). Each refusal is reported with its reason, as in the single run (`B/rules/run_cell.py`, statuses).

| Guard | Why |
|---|---|
| All existing asserts (`B/rules/replay_base.py:94-100`, `121`, `136-137`): pensions, SPIA, `Lambda`, QCD, contributions, gain fraction, negative other income, state pension exemption, Part D base premium, ACA | Unchanged. `pension_couple` lands here (`piBar_in`). Not confirmed until it is solved (`married_specs.md` section 4). |
| `etaOptimize` | The LP picks each year's split of the surplus between the spouses (`owl/plan.py:3783-3795`), so there is no fixed share to replay. |
| any `phi_j < 1` | Part of the deceased's balance then leaves the household at death. The replay would have to follow non-spouse heirs. |
| Tier 1 only: two holders in some year | p2's total (`b_ijn[1].sum`) is above $10 nominal while p1's is too, or any non-holder `w`, `x` or `d` is above $10. |
| Tier 1 only: a holder switch other than at `n_d` to `i_s` | There must be exactly one holder each year. |
| Tier 1 only: a survivor under 59½ at `n_d` | After n_d, the 10% pre-tax penalty is per person (`owl/plan.py:3893`, `penalty = 0.1 if n < self.n595[i]`). Replaying it needs a per-year n595 for the holder, which Tier 1 does not carry. Owl's Roth early-withdrawal rows end at n_d for both people (`owl/plan.py:3322`; docstring `3316-3318`: a surviving spouse keeps the deceased's Roth as an inherited Roth). So they are not the reason for this guard. The guard is conservative. |
| Tier 2 only: a person under 59½ in some year while both are alive, who holds Roth money | Owl's Roth early-withdrawal rows (`owl/plan.py:3297-3330`) bind for that person until `min(n595[i], n_d)`. Tier 2 does not replicate them. It either blocks that person's Roth top-up in those years and counts it (`roth_early_blocked`), or refuses the case; which of the two is open (G.2 Q3). The 10% pre-tax penalty is replicated per person (`year_taxes2`, B.4). The age-free maturation floor applies to anyone who converted. Both tiers count it (`roth_retainer_breach`) and do not enforce it. |

**What M1 does not represent.** These are modelling limits, not refusals:

- the record's IRMAA look-back on salary (`mcc/project.py:185-189`; Owl gets no `previousMAGIs`, as for singles);
- the record's flat state tax (Owl uses its own state tables, as for singles).

### A.7 Mappings considered and rejected

- **Both live to their own 95.** `life_expectancy = 95` for each, so the younger spouse outlives the other. The sibling's variant of IV-1_r3 (`map/probe_plan.json`) gave:
  - `n_d = 34`;
  - single filing from 2060;
  - chi 0.6;
  - survivor SS of $70,606.

  That puts a 0- to 4-year survivor phase, and a 40% spending cut, into a record that has neither.
- **Split accounts by s, or eta = 0.5.** This creates two holders, needs Tier 2, and adds LP degeneracy (A.3). Nothing in the record supports it.
- **Option A for SS.** It overpays by up to about +40% (`probe_ss.json`, IV-1_r0 +40.6%).

---

## B. The V0-V7 rule for two people

### B.0 Two tiers

| | Tier 1: one holder | Tier 2: two holders |
|---|---|---|
| Cases | All 12 record specs under M1; the survivor arms S1/S2; the single version of a record (F.4) | The vcases couples: `couple_doc`, `tests_couple`, `couple50`, `big_ira_couple`, `modest_couple`, `age_gap_couple` |
| Code | A `params_from_plan` branch, plus 2 lines in `rule_params` and plumbing | New `rules2.py` with per-person state, its own `Year2` and `year_taxes2` |
| Rule | `rule_variant`, with the flag-guarded variant branches of B.3 | Step-by-step generalisation (B.4) |
| Single path | Untouched (the N_i = 1 branch is the current code) | Not used for singles |

### B.1 Tier 1: params for the holder

Define the holder h(n) for every plan year n from Owl's solved plan:

- h(n) = the person i with `b_ijn[i, :, n].sum() > $10`.
- Under M1, h(n) = 0 for every year.
- Under S2 (p1 dies), h(n) = 0 for n < n_d and 1 for n ≥ n_d. The balance moves at the end of year n_d - 1 (`owl/plan.py:3826-3859`). The reviewer's probe confirms the switch at exactly n_d = 24 for IV-1_r3. p2's total stays at most $3.21 before n_d (`map/rv_rule_probe.json`, S2).
- `rmd_on[i, n] = (beta_ij[i, 1] > 0) and (n < horizons[i])`. This mirrors which RMD rows Owl writes (`owl/plan.py:3084-3093`).

`params_from_plan` (`B/rules/replay_base.py:92-186`) becomes: if `N_i == 1`, run the current body unchanged; otherwise, run the married branch below. Field by field:

| Field | Single read (line) | Married read |
|---|---|---|
| assert | `N_i == 1` (94) | N_i in (1, 2), plus the A.6 guards |
| tax schedules | `taxParams`, `seniorBonusSchedule`, `filingStatusIndex_n` with `p.i_d, p.n_d, p.N_i` (102-104) | Unchanged. They already handle couples: MFJ for n < n_d, single after; the senior bonus counts the people aged 65 and over. |
| state schedule | `st_schedule(states, p.N_i, p.n_d, ...)` (108-109) | Unchanged, except the `st_re_a/b` rows: the holder's row per year, `st_re_a[0, n] := re_cap_in[h(n), n]`. Line 265 then reads the right row. |
| `alpha` | `alpha_ijkn[0, :, :, :N]` (140) | `alpha[:, :, n] = alpha_ijkn[h(n), :, :, n]` |
| `n595` | `n595[0]` (144) | `n595[h(0)]`. Under M1 this is 0 for every draw (p1 ≥ 59½). Guard: the survivor is at least 59½ at n_d. |
| `rho` | `rho_in[0]` (145) | `rho[n] = rho_in[h(n), n]·rmd_on[h(n), n]`. The probe confirms that the survivor's planned pre-tax withdrawal equals `rho_in[1]·b` exactly (S2). |
| `zeta` | `zeta_in[0, :N]` (146) | `zeta_in[:, :N].sum(0)`. This includes the spousal and survivor amounts Owl put in `zeta_in` (`owl/socialsecurity.py:781-815`). |
| `med_frac` | `months[0] / 12` (171) | `months.sum(0) / 12`. This is exact: Owl's premium is per person times a tier set by household MAGI (`owl/tax_federal.py:578-614`), and `rb.medicare` is linear in `med_frac` (`replay_base.py:196-213`). |
| `med_status` | `irmaaStatus(p.horizons, n)` (173) | Unchanged. It is already joint for couples while `n - 2 < min(horizons)`. |
| `x_plan`, `w_plan` | `x_in[0]`, `w_ijn[0]` (177-178) | `x_in.sum(0)`, `w_ijn.sum(0)` (the holder's value plus at most a $10 token) |
| `b0` | `beta_ij[0]` (181) | `beta_ij.sum(0)` |
| `other_inc` | `other_inc_in[0]` (182) | `.sum(0)` |
| `yob` | `yobs[0]` (185) | Unchanged (p1). |
| new fields | none | `yob2`, `I = N_i`, `n_d`, `i_d`, `i_s`, `horizons`, `holder` (length N), `rmd_on`, and `b_plan` / `d_plan` = `b_ijn.sum(0)` / `d_in.sum(0)` |

Outside `params_from_plan`:

- **`rule_params`** (`B/rules/rules.py:93-117`): lines 96 and 110 read `plan.b_ijn[0]` and `plan.d_in[0]`. They become `getattr(P, "b_plan", None)` and `getattr(P, "d_plan", None)`, falling back to the current read when absent. For singles that is exactly the old value.
- **`cases.py`**:
  - `check_single` (`B/rules/cases.py:173-177`) becomes `check_supported`, which accepts one or two names. The married copy drops the refusal by `married_specs_excluded` (`143-145`).
  - The SS-cut swap (`384`) uses `sp.zeta_in[:, :N].sum(0)`.
  - `_plan_info` (`254-270`) records household sums plus per-person columns.
  - The setup cache path and key include the mapping id (F.9).
- **`run_cell.cell`** (`B/rules/run_cell.py:81-141`) adds new keys to every cell the married copy writes: `married_rev`, `mapping`, `tier` and `date_pin`. Couples' cells also get `first_fail_age_p2`, `n_d`, `i_d`, `i_s`, `holder_switch` and `survivor_years`. `RULES_REV` (`run_cell.py:48`) stays "2026-12-06b" on single cells. Single outputs gain only these added keys and the new events of B.5, and the E1 comparison allows exactly those.
- **`truth_phase`** (`B/run/truth_phase.py:52-53`) records `x_in` and `w_ijn` per person. The existing keys become household sums, which equal p1's under M1.
- **Owl pins.** The adapter pins Roth conversions only, per person (`adapter/core.py:28-30`, `268-300`). Every withdrawal is re-planned on each path. The truth (F.5) needs exactly this. It is not a replay of fixed decisions, so check E7 uses a separate patch that pins withdrawals as well (E7).

**Why Tier 1 is exact under M1.** These are the tax terms in `year_taxes` (`B/rules/replay_base.py:223-278`):

- Ordinary income, SS taxability, LTCG rooms, NIIT, the senior bonus and IRMAA all depend on household sums and on the filing-status tables, which already come from Owl's couple schedules.
- Interest and Q depend on the taxable balance, which one person holds.
- The penalty is per person (`owl/plan.py:3893`). Only the holder draws pre-tax, so `n < n595[h]` is exact.
- The state retirement exemption is per person, and the holder's row is exact.
- The Medicare premium is linear in coverage months (above).

The rule's inputs are all household numbers: shares, RMD, HSA cap, the income cap target `O_plan = G_n + e_n`, and xmax. So the married replay of an M1 plan is the single replay run on the household. The probe on IV-1_r3 agrees: on the plan's own rates, V0 funds the need every year, conversions are within $17.53 a year and heirs within +0.0074% (`map/rv_rule_probe.json`, M1).

### B.2 Is any rule refinement structurally required?

- **For the record specs under M1: no.** The only married-specific effects reach the rule through data:
  - wider MFJ brackets in `O_plan` and in the tax function;
  - two premiums in the HSA cap and in cash;
  - two SS start years in `zeta`;
  - a household conversion cap.

  Whether a married-aware step would do better is tested in section D. The same variants run on singles, so a gain can be attributed to marriage or not.
- **For two holders (vcases): yes, but as plumbing:**
  - per-person state;
  - per-person RMD and penalty;
  - a household HSA cap;
  - the death transfer;
  - deposits by eta.

  B.4 lists each step.
- **Candidate refinements specific to two holders:** VM2 (household xmax) and VM3 (older spouse first). These are choices the single rule never faces.

### B.3 The edits to rules.py, and bit-identity of the single path

The married copy of `rules.py` gets these edits, and no others:

1. **`rule_params`** (`rules.py:93-117`):
   - the `b_plan`/`d_plan` fallback at lines 96 and 110 (Tier 1);
   - new `RuleParams` fields, all defaulting to None and never read by V0-V7:
     - `head` (N,): VM1/VS1 headroom (D);
     - `magi_plan` (N,), from `plan.MAGI_n` (`owl/plan.py:655`), and `irmaa_plan_tier` (N,): for VM4 and the IRMAA counter;
     - `n_d`: for VS1.

   `Params` (`replay_base.py:38-89`) is not changed for singles.
2. **`Variant`** (`rules.py:614-633`), new fields with V0 defaults:
   - `cap_target` ("plan" or "edge");
   - `edge_window` (None, or a number of years before n_d, for VS1);
   - `irmaa_guard` (False).

   `TOPUP_MODES` (`635`) gains "cap_room_roth_last" for VM5, with its own slot order next to `CAP_ROOM_SLOTS` (`636`). `__post_init__` checks the new fields.
3. **`VARIANTS`** (`638-651`): VM1, VM4 (`optimized_only=True`), VM5 and VS1.
4. **`rule_variant` step 3** (`801-812`): the target stays the literal expression `R.O_plan[n] * s` when `cap_target == "plan"`. Otherwise it is `(R.O_plan[n] + R.head[n]) * s` in the years the variant covers.
5. **`rule_variant` step 3b** (new, after line 812, under `if V.irmaa_guard:`): VM4's conversion cut.
6. **`rule_variant` top-up** (`813-838`): a `cap_room_roth_last` branch, with slots taxable, pre-tax within L, HSA, pre-tax above L, Roth.
7. **Counters** (tracking only), in these places:
   - `EVENTS`, `EVENT_DOC`, `PP_EVENTS` (`654-702`);
   - `computed_events` (`705-718`);
   - `_record` (`864-932`);
   - in `replay_v` (`934-1038`), while counters are on: the last four conversions and the path's Roth returns, for the retainer floor (B.5).

Bit-identity then rests on each new branch being inert when its flag is off. This is checked, not assumed, after the variant code has landed:

- **E6:** each new variant with its flag off equals V0 bit for bit, on single and married cells;
- **E1:** single cells through the married copy match the stored cells, and `Params` match field by field (E).

For E1, the broad and married modules are loaded under distinct names with `importlib.util.spec_from_file_location`, as `B/topup/checks/a_v0_regression.py:107-108` does. Both copies otherwise import as bare `replay_base`/`rules` (`B/rules/cases.py:32`, `rules.py:68`), and one process would then compare a module with itself.

### B.4 Tier 2: the rule for two holders, step by step

State is `b (P, I, 4)`. Plan shares are per person:

- `fw[i, j, n] = w_ijn / b_ijn`
- `fx[i, n] = x_in / b_i1n`

They use the same `share()` rule as `B/rules/rules.py:99-100`. Note that `share(1.0, 1.0)` is 0: a $1 token's conversion is not replayed. Every step below names the single step it generalises (`B/rules/rules.py:759-853`).

| Step | Single (lines) | Two people |
|---|---|---|
| 1. Shares | `x = min(fx·b1, xmax)`; `w = fw·b` (766-768) | `x_i = min(fx_i·b_i1, xmax)` for each person (Owl's per-person cap, `owl/plan.py:3409-3418`); `w_ij = fw_ij·b_ij`. V5 (fixed real) uses `x_in`, `w_ijn` × s per person. A person past their horizon has b = 0, so everything is 0. |
| RMD room | `x ≤ b1 - rho·b1` (781-784) | Per person, with `rho_eff = rho_in[i, n]·rmd_on[i, n]` |
| HSA cap | `w3 ≤ hsa_room` (788-790) | Household: `Σ_i w_i3 ≤ hsa_room` (`owl/plan.py:3524-3536`), with each `w_i3` scaled down pro rata. Counter `hsa_cap_joint`. |
| 2. RMD floor | `w1 = min(max(w1, rmd), b1 - x)` (792-796) | Per person. Counters `rmd_floor_p{1,2}`. |
| 3. Income cap | `pretax_to_target` on the pre-tax outflow (802-812) | Ordinary income depends only on `Σ_i (w_i1 + x_i)`; the penalty and the state exemption do not enter O. So `pretax_to_target` runs on the household outflow with `rmd = Σ rmd_i`, and the existing one-dimensional bisection is reused. `over = Σ(w_i1 + x_i) - max(P1, Σ rmd_i)`. Cut conversions first, pro rata to `x_i`, then withdrawals above each RMD, pro rata to `w_i1 - rmd_i`. Counters `income_cap_cut_p{1,2}`, `rmd_over_cap_p{1,2}`. |
| 4. Top-up rooms | `rooms = b - w_base`, pre-tax less x, HSA within the cap (814-821) | Per (i, j) for taxable, pre-tax and Roth. Within the pre-tax group the rooms form two sub-slots: penalty-free persons first (`n ≥ n595_i`), then penalised persons. HSA group room = `min(Σ_i room_i3, cap3 - Σ_i w_base_i3)`, split across persons pro rata to `room_i3`. Capping each person by the household's remaining room would count the cap twice. This is latent for now: no vcases couple holds an HSA (`map/vcases_couples.json`, `hsa_k` null). |
| Top-up order | `order_fill(E, rooms, order)` (131-139) | Group order by variant: V0 = taxable, pre-tax, HSA, Roth; V2 = Roth before HSA; V6 = (0, 3, 2, 1). `order_fill` runs on group rooms `(P, groups)`. Each group's fill is split across persons: penalty-free persons first, then pro rata to rooms within each sub-slot. VM3 changes this split (D). |
| V7 slots | L = `P1cap - (w1 + x)`; five slots (823-836) | L is household. `slot_a = min(L, Σ_i room_i1)`, filled by the same rule as the pre-tax group: penalty-free persons first, then pro rata to rooms. |
| Fill | `Y.fill(alloc, Emax)` (838) | A new `Year2` for `(P, I, 4)` state, because the current `Year` assumes `(P, 4)`:<br>- `taxes` passes `self.b[:, 0]`, which is the taxable account (`rules.py:186`);<br>- `cash` sums `w.sum(axis=1)` (`190`);<br>- `fill` masks with `active[:, None]` and `active` (`219-220`, `233-234`). With P = I = 2, the last one silently masks along the person axis; `spending_v` can replay exactly 2 failing paths (`1047-1056`);<br>- `fak` is one value read from `alpha[0]` (`166`).<br>`Year2` sums persons in `taxes`/`cash`, masks with `active[:, None, None]` and `active[:, None]`, and keeps `fak` per person. E5 tests it with P = 2 and P = 3. |
| Deposits | `d` into the taxable account (`B/rules/rules.py:982-987`) | `d_0 = (1 - eta)·d`, `d_1 = eta·d` for n < n_d; all to `i_s` for n ≥ n_d (`owl/plan.py:3796-3805`) |
| Carryover | per account at the path's returns (1016-1025) | Per (i, j) at person i's returns `R[i, j]` (`alpha_ijkn[i]`). Each person glides over their own horizon (`owl/plan.py:2092-2094`, `2153-2159`), so unequal horizons give unequal returns. At the end of `n_d - 1`: `b[i_s, j] += phi_j·b_end[i_d, j]` at the deceased's returns, then `b[i_d] = 0` (`owl/plan.py:3813-3859`). Counter `death_transfer`. |
| Success test | `spend < need·(1 - tol)` (989) | Unchanged. The need is the household need scaled by `xi_n`, which carries chi after n_d. |
| Estate | sum of accounts, heirs' tax on pre-tax (1028) | Sum over persons. After n_d only the survivor holds money. |

`year_taxes2` is `year_taxes` with these differences:

- interest and Q on `Σ_i (b_i0 - w_i0 + d_i)·fak_i`, with each person's `fak_i` from their own alpha;
- `penalty = 0.1·Σ_i w_i1·[n < n595_i]`;
- state exemption `Σ_i min(re_cap_in[i, n], w_i1 + x_i)`.

Everything else is unchanged.

**Cross-check of the tiers** (E8):

- On M1 records, p2 is identically zero, and Tier 2 must agree with Tier 1 within $0.01 on every path-year.
- On S2, the two tiers treat the $1 token differently: Tier 1 merges it into the household, and Tier 2 holds it apart and does not replay its conversion. There the test is the tie band.

### B.5 New counters (tracking only)

All of these go into the married copy's `EVENTS` and `PP_EVENTS`, so they reach each cell's counters and per-path arrays. None of them feeds back into `w`, `x` or `d`. E6 checks that the replay's numbers are identical with counters on and off.

| Counter | Tiers | Event (path-year) | $ |
|---|---|---|---|
| `roth_retainer_breach` | 1, 2, single | A Roth draw (shares or top-up) leaves `b_R - w_R` below `F_n = Σ_{dn=1..4} x_{n-dn}·Π_{k=n-dn}^{n-1}(1 + r_R,k)`, where `r_R` is the path's realised Roth return. This mirrors Owl's row (`owl/plan.py:3260-3295`). Conversions before year 0 come from `myRothX_in` at 1.10 a year; they are zero for the records. | `F_n - (b_R - w_R)` |
| `income_cap_cut_headroom` | 1, 2, single | The income cap cut (`cut + wcut > EPS`) in a plan-year with VM1 headroom `head_n ≥ $5k` (real) | cut |
| `irmaa_tier_above_plan` | 1, 2, single | Premium year n where the replay's IRMAA tier, computed from `magi2` as `rb.medicare` does (`replay_base.py:196-213`), exceeds the plan's tier `irmaa_plan_tier[n]` | premium at the replay's tier minus premium at the plan's tier |
| `irmaa_guard_cut` | VM4 | VM4 cut a conversion | cut |
| `irmaa_guard_undone` | VM4 | The top-up pushed MAGI back above VM4's threshold in the same year | excess MAGI |
| `death_transfer` | 1 (S-arms), 2 | Balances moved at the end of n_d - 1 | moved |
| `survivor_rmd_unmodeled` | 1, 2 | A survivor holds inherited pre-tax with `rmd_on` = 0, which mirrors Owl | survivor pre-tax |
| `income_cap_cut_p1/p2`, `xmax_p1/p2`, `rmd_over_cap_p1/p2`, `rmd_floor_p1/p2` | 2 | per person | as the single counter |
| `hsa_cap_joint` | 2 | the household HSA cap clipped | blocked |
| `deceased_share_after_death` | 2 | should be 0; a nonzero value is a bug | |
| `roth_early_blocked` | 2 | a Roth top-up blocked for a person under 59½ (A.6) | blocked |

Every cell also stores the plan's `head_n` and `irmaa_plan_tier` once in `plan_info`. Each trigger in D is then a formula over stored fields.

---

## C. The survivor phase

### C.1 Owl's timeline around the first death

Passings are at the end of a year (`owl/plan.py:502`). Owl sets `n_d = min(horizons)` and `i_d` = the person with the shorter horizon (`owl/plan.py:518-521`):

| Item | Year n_d - 1 (last year of the deceased) | Year n_d | n_d + 1 | n_d + 2 on |
|---|---|---|---|---|
| Deceased's accounts | Draws and takes the RMD. No conversion in the last two years alive (`owl/plan.py:3459-3464`). Gets the eta share of any deposit. | Moved to the survivor at the end of n_d - 1, at the deceased's returns, × phi_j (`3826-3859`) | 0 | 0 |
| Filing | MFJ | single (`tax_federal.py:1169-1177`) | single | single |
| IRMAA table | joint | joint (the look-back reaches a joint year) | joint | single (`tax_federal.py:350-364`) |
| Spending xi | 1 | chi (`owl/spending.py:57-58`) | chi | chi |
| SS | both | the survivor gets max(own, survivor benefit) (`owl/socialsecurity.py:811-815`); the deceased's stream stops | same | same |
| Medicare | both (months per person, `tax_federal.py:397-434`) | survivor only | same | same |
| Deposits | eta split | all to `i_s` (`plan.py:3802-3805`) | same | same |
| Survivor RMD on inherited pre-tax | n/a | only if the survivor had starting pre-tax (`plan.py:3084-3093`) | same | same |
| Roth early-withdrawal rows | per person while under 59½ | none (`plan.py:3322` stops at n_d) | none | none |

### C.2 Tier 1 support

Everything in C.1 except the account transfer is already in the data that `params_from_plan` reads:

- filing status, IRMAA status, chi in `xi_n`, survivor SS in `zeta_in`, Medicare months;
- the senior bonus count and the state schedules, through `n_d` / `i_d`.

When the deceased is the holder, the transfer is a change of holder. The household state `b (P, 4)` carries on without a break. Year n_d - 1 earns at the deceased's alpha (`h(n_d - 1) = i_d`); from n_d, the survivor's alpha and `rho` apply. With phi = 1, this is Owl's carryover.

The probe agrees only to within tolerance: on IV-1_r3's own rates under S2, V0 funds the need every year and heirs are +0.0073% (`map/rv_rule_probe.json`, S2). But the taxable withdrawal is off by up to $506.64 (year 29, five years after n_d = 24), and deposits total $200,157.88 against Owl's $198,862.11. This gap must be traced before the S2 arms run (F.2 step 6).

### C.3 The RMD quirk and the $1 token

Owl writes RMD rows only for a person with pre-tax at the start (`beta_ij[i, 1] > 0`, `owl/plan.py:3085`). Under M1 with p1 dying first (S2), p2 has no starting pre-tax. Owl's survivor would then hold p1's inherited pre-tax with no RMD. The replay would mirror Owl (`rmd_on` = 0) and count `survivor_rmd_unmodeled`.

So the S2 arm gives p2 a pre-tax token of $1 (0.001 $k), and the rows exist.

- In the probe, p2's total stays at most $3.21 before n_d, under the $10 two-holder guard. The survivor's planned pre-tax withdrawal equals `rho_in[1]·b` exactly.
- The token converts $1 in year 0. Tier 1 merges it into the household. There the household xmax clips p1's $100k plus the token's $1, so the replay's year-0 conversion is $1 below Owl's (`rv_rule_probe.json`, S2: `x_max_abs_err` 1.0 in year 0).
- S1 (p2 dies, p1 survives) needs no token: p1 holds the pre-tax from the start, and the holder never switches.

### C.4 Survivor arms: modelling choices, not record-derived

Death at 85 gives `n_d = 86 - (p1's age in 2026)`: 24-26 for IV-1 and 16-19 for BU-4. Since `planning_year = birth_year + 95` in every draw, the survivor phase is exactly 10 years for every record (`owl/plan.py:504`; the probe gives horizons [24, 34], so N - n_d = 10).

| Arm | Case id | Death | chi | Token | Holder | What it isolates |
|---|---|---|---|---|---|---|
| S2 | `<record>@S2` | p1 at 85 (`life_expectancy[0] = 85`) | 100 | p2 pre-tax $1 | 0 → 1 at n_d | The transfer, single filing, survivor SS (p2 steps up to p1's benefit, and the household loses p2's own), one Medicare, the IRMAA switch at n_d + 2, the survivor RMD. The need stays the same throughout ("all else equal"). |
| S2-60 | `<record>@S2-60` | as S2 | 60 (Owl's default, `plan.py:531`) | yes | 0 → 1 | The effect of the survivor spending cut |
| S1 | `<record>@S1` | p2 at 85 | 100 | none | 0 throughout | The filing and IRMAA switch and the loss of p2's SS, with no money moving. There is no step-up for p1: under option B, `s_owl ≤ 0.5` for IV-1 and BU-4, so p1's own benefit is at least p2's, and Owl pays p1 max(own, survivor) = own (`owl/socialsecurity.py:811-815`). In the reviewer's IV-1_r3 build (no solve), `zeta_in[0]` is unchanged at n_d and `zeta_in[1]` is 0 from n_d. E4 checks this per record. |

The converter takes these as explicit flags (`--death p1@85|p2@85 --chi 100|60 --token`). Each one is recorded in the manifest's `mapping` and in the case id. So no S-case can pass as a record case, and no arm can overwrite another's cells or setup cache (F.9).

### C.5 Tier 2 survivor

B.4 covers the transfer, deposits and per-person RMD. The vcases couples use chi = 0.6 and eta = 0.5 (`map/vcases_couples.json`), Owl's defaults.

- `age_gap_couple` has a 27-year survivor phase (`horizons` [13, 40], `n_d` 13).
  - Jamie's under-59½ years are 0 to 5 (`n595` [0, 6]; `owl/plan.py:510-512`). They fall while both spouses are alive, and Jamie holds $40k of Roth. So Jamie comes under the Tier 2 guard "a person under 59½ who holds Roth money" (`roth_early_blocked`, or a refusal; G.2 Q3), and under the per-person 10% pre-tax penalty.
  - The survivor-at-n_d guard does not fire: Jamie is about 66 at n_d.
- `couple_doc` falls under the same Tier 2 guard: Alex's `n595` is 1, and Alex holds $130k of Roth.
- `pension_couple` is refused (pension).

---

## D. Refinement variants

House rules for every new variant:

- No path-level re-solve.
- Decisions use start-of-year information only (`Year.start_of_year_view`, `B/rules/rules.py:155-172`).
- Roth stays last in the top-up, as the owner prefers. `roth_while_pretax_left` must stay 0.
- Each variant is a `Variant` entry. With its flag off, it equals V0 bit for bit (E6).
- VM1, VM4 and VM5 are not specific to couples. They run on the 52 single cases and on the married records alike (F.3).

### D.1 The variants

**Plan headroom (used by VM1, VS1, T1 and the counter `income_cap_cut_headroom`).** For each plan year n:

- `edges_n`: the cumulative federal bracket edges at the plan's gamma, for that year's filing status (`P.delta_unit[:, n]·gamma_plan[n]`, cumulated).
- `tol_n = $1·gamma_plan[n]`.
- `top_n` = the smallest edge `e ≥ G_n - tol_n`.
- `head_n = max(0, top_n - G_n)`.

When Owl's LP fills ordinary income to a bracket edge, the edge is the plan's chosen ceiling, and `head_n` is 0 there. This happens because Owl bounds its bracket variables at `DeltaBar_tn` (`owl/plan.py:3096-3099`). In IV-1_r3, 10 of the 11 years with an interior conversion (n = 22-31) sit within $0.008 of the 15%/25% MFJ edge, on either side. Only n = 21 sits $4,315 inside a bracket (`map/rv_rule_probe.json`, M1, `interior_conversion_years_G_vs_edge`). Without the tolerance, the headroom in those years would swing between about $0 and a whole bracket width ($181,954-$245,511 nominal), on LP round-off. Each cell's `plan_info` reports two counts:

- plan-years with `|G_n - nearest edge| < tol_n`;
- plan-years with `head_n ≥ $5k` (real), which are the only years where VM1 can change anything.

| Id | Tier | Plans | Off (V0) | On | Trigger (a formula over stored fields; B.5) |
|---|---|---|---|---|---|
| **VM1** bracket-edge cap | 1, 2, single | both | Income-cap target `O_plan[n]·s` | Target `(O_plan[n] + head_n)·s`. In years where the plan sits inside a bracket, it caps at that bracket's top, not at the plan's dollar. | **T1.** (a) `income_cap_cut_headroom.path_years` is more than 10% of (paths × plan-years with `head_n ≥ $5k`) on mc100; and (b) paths with `income_cap_cut_headroom` years ≥ 1 have a higher rule-failure rate than the other paths (record-cluster bootstrap 95% CI excludes 0), or a median heirs gap more than 1 point worse. |
| **VM4** IRMAA guard | 1, 2, single | optimized only (the base plan converts nothing, `B/rules/cases.py:191-193`; xmax is 0 then, `rules.py:115`) | No IRMAA term | After the income cap and before the top-up, cut conversions (never spending, never RMDs) so that this year's MAGI, read in the start-of-year view, stays at or below the threshold just above the plan's tier for premium year n + 2. The threshold is the bracket value for `irmaaStatus(horizons, n + 2)` times `g_n·(1 + i_n)(1 + i_{n+1})`, where i is the plan's expected inflation (`R.tau_exp`). Owl's thresholds scale with the premium year's gamma (`owl/tax_federal.py:383-394`), which is not known at the start of year n. The frozen top tier follows `rb.medicare`'s rule. The top-up is not limited: limiting it would put Roth ahead of pre-tax. A top-up that undoes the guard is counted instead (`irmaa_guard_undone`). | **T2.** On mc100, more than 10% of paths have `irmaa_tier_above_plan` years ≥ 1, or the counter's dollar total is above 0.02 years of the need per path. A couple pays two premiums, so each crossing costs double. |
| **VM5** cap-aware, Roth last | 1, 2, single | both | V0's order | Slots: taxable, pre-tax within L, HSA, pre-tax above L, Roth. This is V7 with Roth back in last place (`B/rules/rules.py:636`, `823-836`). | None. It answers whether V7's gain comes from the cap-aware split or from putting Roth ahead of pre-tax above the cap. That is a single-person question too, so it runs on both without a condition. |
| **VS1** pre-death bracket fill | 1 (S-arms), 2 | both | as V0 | VM1's target, in the last 3 MFJ years before n_d only (n_d - 3 ≤ n ≤ n_d - 1). On paths richer than the plan, the scaled shares can then use MFJ brackets before single filing starts. Owl blocks the deceased's conversions in the last two years (`owl/plan.py:3459-3464`), so in those years VS1 acts on pre-tax withdrawals. | **T5.** On S2 cells: rule failures whose first failing year falls in [n_d - 1, n_d + 3] are more than twice as frequent per year as in the other years, or `rmd_over_cap.by_year` jumps after n_d. `first_fail_year` and `n_d` are in each cell. |
| **VM2** household xmax | 2 | optimized | `x_i = min(fx_i·b_i1, xmax)` | When `x_i` is capped and the other spouse has pre-tax and `x_k < xmax`, move the excess to the other spouse's conversion (each still ≤ xmax), never above the household's share total | **T3.** `xmax_p1` or `xmax_p2` binds while the other spouse has room and pre-tax, on more than 10% of path-years, together with a pre-tax-heavy estate on the rule-failure paths. Read only if E9's spouse-order test passes. |
| **VM3** older spouse first | 2 | both | Within-group split: penalty-free first, then pro rata; the cap cuts pro rata | The top-up takes pre-tax from the older spouse first (earlier RMDs, shorter horizon). The income cap cuts the younger spouse's conversion first, so the older spouse's pre-tax base shrinks sooner. | **T4.** More than 75% of the `rmd_over_cap` path-years are on the older spouse (`rmd_over_cap_p1/p2`), or the survivor's `rmd_over_cap` after n_d hits more than 10% of paths. Read only if E9's spouse-order test passes. |
| V6, V7 | 1, 2 | both | as defined (`B/rules/rules.py:647-650`, `order_fill` at `131-139`) | as defined | Re-run so that the results compare with the single top-up test. They put Roth ahead of some pre-tax, so they are reported, not adopted. The top-up report leaves the choice to what "Roth last" means to the owner (`B/topup/report.md`, Recommendation). |

**T6 (married against single, paired).** Each pilot record also runs as a single household (F.4: same money, need and draws; single filing, one SS stream, one premium). T6 compares married V0 with the single version of the same 16 records:

- the difference in rule failures per 100 paths;
- the difference in median heirs;

each with a record-cluster bootstrap 95% CI. T6 fires when the CI of the rule-failure difference lies above 0, or the heirs gap is more than 2 points worse. The unpaired comparisons (IV-1 against IV-4, BU-4 against BU-1) are reported for context only, because their funded ratios differ (IV-1 0.04-0.69 against IV-4 0.00-0.34; `married_draws.json`). T6 opens an investigation; it does not adopt a variant.

### D.2 Failure classes

These are the classes used in `B/report.md:129-132` and in the top-up report:

- **Fail.** The rule fails a path when spending falls below need × (1 - 2e-5) in some year (`rules.py` `Settings`). Owl fails a path when its sustainable spending is below target × (1 - 1e-6) (`adapter/core.py:381`).
- **Classes at band b:**
  - *market*: Owl's spending is below need × (1 - b);
  - *rule*: the rule's spending is below need × (1 - b), and Owl's is above need × (1 + b);
  - *tie*: any other failing path.
- **Bands.** The main band is 0.1%, with 0.2%, 0.31% and 0.64% shown, as for singles. The married band `b_m` is the larger of:
  1. the largest per-path spending gap between Owl F03 and Owl "today" on the married base cells (2 per record);
  2. the largest Owl miss on "rule funds, Owl fails" paths at 0.1%.

  For singles these two gave 0.638% and 0.31% (`B/report.md:663-664`, `49`).
- **"Rule funds, Owl fails"** is reported for every variant, with how many of those paths carry `roth_retainer_breach` years. For singles this class had 4 paths at 0.1% (`B/report.md:49`).

### D.3 Adoption rule

A variant is adopted when all of the following hold. Each is judged on mc100, pooled over the 10 distinct scenarios (faster_healthcare_costs is left out, as in `B/report.md:149`) and over the plans the variant runs on. Each must hold at both the 0.1% band and `b_m`.

1. Its trigger fired on V0. VM5 has no trigger.
2. **Paired gain.** Let r be the number of paths that are V0 rule failures and are not rule failures under the variant, and k the reverse. Then:
   - r > k, by an exact two-sided binomial test of r against k at p < 0.05;
   - the variant has at least 25% fewer rule failures than V0.

   A record-cluster bootstrap 95% CI of the change in rule failures per 100 paths is reported alongside.
3. No cell (record × plan × scenario) has a failure rate more than 2 points above V0's.
4. On paths both fund, median heirs change by no less than -0.5%.
5. **Direction check, replay only.** The s1001x1000 base cells have no Owl truth, so they count failures, not rule failures. There the variant's failure rate must not be above V0's.
6. **Roth last holds** (`roth_while_pretax_left` = 0). A variant that breaks it is reported, and the choice goes to the owner.

**Married or general.** A variant adopted on married data counts as a married refinement only if its married effect beats its effect on the single versions of the same 16 records. The paired difference, (married change in rule failures per 100 paths) minus (single-version change), must have a record-cluster bootstrap 95% CI that excludes 0. Otherwise it is a general rule change. It is then judged by items 1-6 on the 52 single cases as well, which already have truth, and adopted for everyone or for no one.

**The rule checked on the single top-up data.** V7 at 0.1% (`B/topup/report.md`, sections A and B):

- rule failures fall from 1,318 to 525 (-60%);
- r = 800, k = 7;
- no cell is more than 2 points worse (15 worse cells, all vcases);
- heirs rise;
- the 1,000-path failure rate falls from 32.25% to 31.52%.

So V7 passes items 2-5 and fails only item 6, which is the owner's decision. The rule does not reject V7 on its measured effect. V6 is the same case.

### D.4 Power

Expected V0 rule failures on the pilot's married paths (16 records × 2 plans × 10 scenarios × 100 = 32,000 paths). The single data by funded ratio, from `B/analysis/tables/B_class_by_case.csv` joined to `married_draws.json` `single_calibration`:

| FR band | Single cases | Rule failures per 100 paths |
|---|---|---|
| 0 to 0.35 | IV-4 | 0.044 |
| 0.35 to 0.6 | 3 BU-3 | 1.50 |
| 0.6 to 0.7 | 19 BU | 2.00 |
| 0.7 to 0.8 | 10 BU | 1.26 |

What that implies for the pilot:

- **IV-1** has FR 0.04-0.69, with six draws at 0.35 or more. Its 16,000 paths would give about 7 rule failures at IV-4's rate, or about 240 at the BU rate for matching FR.
- **BU-4** has FR 0.67-0.74. At BU-1's rate (304 on 16,000 paths, 1.9 per 100; `B/report.md:310`) it would give about 300.

The pilot total is then about 300-550. A 25% cut is 75-135 paths, so with few breaks the binomial test has ample power. Had IV-1 been the only pilot spec and behaved like IV-4, there would be fewer than 10 rule failures, and no variant could pass. These are single-person rates applied to couples, and are not confirmed.

### D.5 What I expect (not evidence)

- IV-1's plans fill to bracket edges in their interior-conversion years. At the $100k cap the conversion is fixed by xmax. So few IV-1 plan-years have `head_n ≥ $5k`, VM1 should change little there, and T1 should be weak.
- T2 is more likely on BU-4. Its constraint keeps 2027 MAGI at or below $208k, just under the joint tier-1 edge (`married_specs.md` section 3), and both spouses already pay premiums.
- V0's top-up draws pre-tax above the cap in 20.38% of single path-years (`B/topup/report.md`, Summary). If couples do the same, most IRMAA crossings will come from the top-up, not from conversions, and `irmaa_guard_undone` will show it.

---

## E. Checks for the build

Each check writes its JSON to `married/checks/out/`. The build is not finished until all pass, or until a failure is explained in the report.

| # | Check | Pass |
|---|---|---|
| E1 | Single regression, run after the variant code lands | (a) `params_from_plan` on all 52 single plans gives identical arrays in every field (`np.array_equal`), with the broad and married modules loaded under distinct names (B.3). (b) Through the married copy: V0 on every single case × both plans × 11 scenarios on mc100 (1,144 cells); V1-V7 on the base scenario mc100 (676 cells); V0 on the base scenario s1001x1000 (104 cells). All are compared with `B/raw/replay` using `a_v0_regression.compare` (`B/topup/checks/a_v0_regression.py:31`). The comparison skips `wall_s`, `setup_s`, `setup_from_cache` and `rules_rev`, and allows as added keys only:<br>- the four top-up events (missing from the stored V1-V5 cells; `tchk_common.py:40`);<br>- the B.5 events;<br>- the head keys of B.1.<br>`RULES_REV` itself is not changed on single cells. |
| E2 | Converter | On all 96 draws, refusals follow A.6. On every solved M1 plan:<br>- p2's `b_ijn`, `w_ijn`, `x_in` and `d_in` are exactly 0;<br>- `filingStatusIndex_n` is MFJ every year;<br>- `n_d = N_n`;<br>- `g_n[0]` equals netSpending (IV-1_r3: $97,589.13);<br>- Owl's SS stream (`zeta_in.sum(0)`) equals the option-B stream of `probe_ss.py` within $1 a year;<br>- once both have claimed, it matches the record within 0.05% a year. |
| E3 | Mean path, Tier 1 (the plan's own rates, `Setup.mean_rates`, `B/rules/cases.py:206-209`) | These are the single run's bars (`B/rules/replay_report.md:236-271`):<br>- the need is funded every year;<br>- conversions are within about $20 a year, and their total within 0.01%;<br>- heirs are within 0.55% of Owl's;<br>- withdrawal gaps are reported, not gated (singles reached $6,016.68).<br>Under S2: the balance at n_d is within 0.01% of `b_ijn[i_s, :, n_d]`, there is one `death_transfer`, and the $506.64 taxable gap of the probe is traced (C.2). |
| E4 | Data pieces | `P.zeta == zeta_in.sum(0)`. On the mean path, the replay's `rb.medicare` equals Owl's `M_n` within $1 every year (IV-1_r3 starts 0, 0, 0, $2,645, $5,438). Under S2: filing single from n_d, IRMAA single from n_d + 2, xi = chi from n_d, and survivor SS = max(own, survivor benefit). Under S1: `zeta_in[0]` unchanged at n_d and `zeta_in[1]` = 0 from n_d. Tier 2: each person's RMD is at least `rho_in·b` wherever `rmd_on`. |
| E5 | Unit tests | Holder detection. Each A.6 guard on a synthetic plan: eta optimize, phi 0.5, two holders, a switch at the wrong year, a survivor aged 58. Tier 2: `Year2` with exactly P = 2 and P = 3 paths against a per-path loop; the deposit split; the transfer timing; the pro rata splits; the HSA group room; `deceased_share_after_death` = 0. VM1's `head_n` against a hand calculation for the 11 interior-conversion years of IV-1_r3. |
| E6 | Counters and flags identity | Counters on and off give identical replay numbers, as the single check (d) did. Each new variant with its flag off equals V0 bit for bit, on 20 single cells and 20 married cells. |
| E7 | Owl pinned to the replay | This is the single check (c) (`B/rules/replay_report.md:273-305`), generalised. Every withdrawal and conversion V0 makes on the mean path is pinned on the holder h(n): p1 before n_d, `i_s` from n_d, and the non-holder pinned at 0. Owl then solves maxSpending on the plan's rates. Mechanism: `B/rules/owl_pinned.py` pins `w[0, j, n]` and `myRothX_in[0]` only (`owl_pinned.py:23-31`, `47-48`). That is valid for M1, where p2's rows are structurally 0. For S2 and Tier 2, the married copy extends `_wl` to `w[i, j, n]` and the conversion pin to `myRothX_in[i]`. Medicare is seeded as in `B/rules/checks/owl_pinned_hsa.py:54-56`, `77` (HSA withdrawals are pinned). Pass: Owl's spending is within about $25 of the need (singles: -$21.12 to +$23.56). Runs: all 16 pilot records × 2 plans under M1; 4 records × 2 plans under S2; `tests_couple` and `modest_couple` under Tier 2 (both hold money). |
| E8 | Tier 2 against Tier 1 | On the 16 M1 pilot plans: within $0.01 on every path-year (p2 identically zero). On S2: per-path spending within the tie band (1e-3 of the need), and a conversion difference of at most the token's $1 a year. |
| E9 | Tier 2 on the vcases couples | E3's bars on the mean path for the 6 couples. For `couple_doc` and `age_gap_couple`, also the count of `roth_early_blocked`. **Spouse-order test:** each couple is re-solved with the names in reverse order. Tier 2's per-path success and heirs must agree within the tie band on at least 99% of the mc100 base-scenario paths before any VM2/VM3 result is read. Owl's split between spouses can be arbitrary (LP degeneracy), and this test shows whether the results depend on it. |
| E10 | Truth sanity | Owl F03 on the mean path funds 100% for every ok plan. The truth's per-person `x_in` and `w_ijn` sum to the household keys. |
| E11 | Roth retainer | On the plan's rates, the replay's floor `F_n` equals the right-hand side of Owl's `roth_maturation` row at the plan's `x` within $1 a year. On the mean path, `roth_retainer_breach` stays at 0, apart from gaps under $25 a year. |

---

## F. The pilot and the full married grid

### F.1 Pilot spec: IV-1 and BU-4, draws r0-r7

- **IV-1** (`married_specs.md` section 5):
  - It is the persona of 11 of the 12 specs.
  - It draws no-income-tax states (TX, TN, FL, NV, WA).
  - It exercises conversions, the income cap, RMDs and two SS starts.
  - It is the married twin of IV-4.
  - Only IV-1_r3 has been solved (1.02 s and 0.33 s, "oscillatory").
- **BU-4** is added for power and for the IRMAA edge:
  - its single twin BU-1 had 304 rule failures;
  - its FR (0.67-0.74) matches BU-1's (0.60-0.75);
  - its MAGI constraint sits just under IRMAA tier 1;
  - it also draws only no-income-tax states (TN, TX, NV, FL, WA);
  - p1 is 67-70, so RMDs come early;
  - s = 0 in every draw, so option B uses s* in all 8 draws, and 4 draws (r1, r2, r4, r5) have gap years.

  No BU-4 draw has been solved.
- Runner-up for either: IV-2.

### F.2 Order of work

1. **Wait for the top-up work to finish.** Then copy `B/rules`, `B/run` and `B/cases` to `married/{rules,run,cases}` and record their md5s. Also copy the broad setup cache, `B/rules/out/setup_cache/*.pkl` (54 files), into the married copy's cache, so the single setups do not need rebuilding.
2. **Pin the date.** Every married phase, and E1, runs with `cases.date` pinned to 2026-12-06, using `run_topup.py`'s `FixedDate` (`B/topup/run_topup.py:7-8`, `33-39`). The setup cache key holds the full date (`B/rules/cases.py:285`). The replay phase asserts that every setup comes from the cache (`B/run/replay_phase.py:48`), and the truth phase exits if not (`B/run/truth_phase.py:105-106`). Without the pin, every job would fail after midnight. The pin also lets the copied single cache match (the key also holds the document hash and the owlplanner version; if those differ, the 52 single setups are rebuilt, in about 4 min). Each cell records `date_pin`. Owl and `params_from_plan` still read the real year (G.1.1).
3. **Build Tier 1, the variants and the counters**:
   - Tier 1: the `params_from_plan` branch, the two `rule_params` lines, `cases.py`, `run_cell.py`, `truth_phase.py`;
   - the variant code and counters of B.3 and B.5;
   - `convert_married.py` with its mapping flags and case ids, plus the married manifest (`plan_start_year` 2026).
4. **Run E1 and E6** before anything married.
5. **Feasibility first.** Run `Setup` (settle the optimized plan, then solve the base plan with zero conversions pinned; `B/rules/cases.py:180-196`). Order: IV-1_r2 (FR 0.69) and BU-4_r4 (FR 0.74), the hardest, then the other 14. A record Owl cannot fund at the need is reported `owl_failed`, with a maxSpending probe, as in the single run.
6. **Run E2-E5, E7 and E11 on the 16 plans.** Trace the S2 taxable gap (C.2) before any S2 cell runs.
7. **Run the pilot grid** (F.3), the truth (F.5), the single versions, the single side grid, then S2, S2-60, S1 and, if wanted, xmax 167.
8. **Analyse.** The single report's tables, with spouse columns. Then the triggers T1-T6, the classes at 0.1% and at `b_m`, the adoption rule, and the married-or-general test.
9. **Build Tier 2** (`rules2.py`, `Year2`, `year_taxes2`) and run E8 and E9. This can overlap the pilot's truth phase. It does not block the record specs.

### F.3 Pilot cells per married record (M1)

| Set | Cells | Definition |
|---|---|---|
| Single grid | 252 | `grid.replay_cells` (`B/run/grid.py:55-69`): 11 scenarios × 2 plans × (V0-V5 on mc100 = 132; V0 on s1001x1000 = 22; V6, V7 on both banks = 88), plus V1-V5 on s1001x1000 for the base scenario = 10. faster_healthcare_costs is kept for schema parity and left out of every total. |
| VM1, VM5 | 22 each | mc100: 10 distinct scenarios × 2 plans; s1001x1000: base scenario × 2 plans |
| VM4 | 11 | optimized plan only: 10 on mc100 + 1 on s1001x1000 |
| Owl truth F03 | 20 | mc100, both plans, the 10 distinct scenarios. faster_healthcare_costs is skipped; it duplicates stress_healthcare path for path (`B/report.md:149`). If a reused analysis script needs those cells, they run last. |
| Owl truth "today" | 2 | Base scenario, both plans. Also feeds `b_m` (D.2). |

That is 307 replay cells and 22 truth cells per record: 4,912 and 352 for the 16 records. VM2 and VM3 are no-ops under M1 (p2 holds nothing), so they run on the vcases couples only.

### F.4 Arms and controls in the pilot

| Arm | Records | Replay cells | Truth cells |
|---|---|---|---|
| **Single version** (`<record>@single`): the same record through the single converter with `filing_status` single. The converter accepts all 96 draws that way (`married_specs.md:30`). Same money and need, single filing, the whole `ss_income` on p1, one premium. | 16 | V0, V6, V7, VM1, VM5 on mc100 × 10 scenarios × 2 plans (100) + VM4 optimized (10) = 110 each | F03 20 each |
| **Single side grid**: the 52 single cases of the broad run, whose truth is stored | 52 | V0 on mc100 and V1-V7 on base mc100 (E1), plus VM1 and VM5 (1,040 each) and VM4 (520) on mc100 for the 10 scenarios, plus VM1/VM5/VM4 on base s1001x1000 (260) | none new |
| **S2** (p1 dies at 85, chi 100%, token) | BU-4 r0-r7 | V0, V7, VS1 on mc100 × 10 scenarios × 2 plans (60) + V0 base s1001x1000 × 2 = 62 each | F03 20 each |
| S2 | IV-1 r0-r7 | base scenario only: V0, V7, VS1 mc100 × 2 plans = 6 each | F03 2 each |
| S2-60 (chi 60%) | all 16 | base scenario: V0, V7, VS1 mc100 × 2 plans = 6 each | F03 2 each |
| S1 (p2 dies at 85, chi 100%) | all 16 | 6 each, as S2-60 | F03 2 each |
| xmax 167 (optional) | all 16 | base scenario, optimized plan: V0, V7 mc100 = 2 each | F03 1 each |

S2 runs in full on BU-4, the spec with more expected rule failures, so that T5 has power. VS1 gives a positive T5 a candidate to test, rather than one more design step.

### F.5 Owl truth

The truth is the same per-path hindsight re-solve as for singles (CFG=F03). `B/rules/truth_cell.py` has no person-specific code and calls `core.simulate`. On each path the adapter pins only the Roth conversions: the first year on the optimized plan, zero in every year on the base plan (`adapter/core.py:268-300`). Claim ages are held at the case values (A.2).

Classes, bands and the "rule funds, Owl fails" report follow D.2. The married band `b_m` is computed from the "today" base cells and the class table before the adoption rule is applied. Both bands are named in every table.

### F.6 Compute estimates

The replay cost per cell comes from the stored grid's `wall_s`, by spec and variant (`B/raw/replay`):

| Spec | mc100, V0-V5 | mc100, V6/V7 | s1001x1000, V0-V5 | s1001x1000, V6/V7 |
|---|---|---|---|---|
| IV-4 (horizon 35-36) | 1.78 s | 2.23 s | 4.82 s | 5.42 s |
| BU-1 | 1.24 s | 1.49 s | 2.56 s | 2.87 s |

IV-1 takes IV-4's timings and BU-4 takes BU-1's. VM cells cost what V6/V7 cells cost. Tier 1 runs the same arithmetic as the single replay, so I assume the single per-cell cost. Per record (307 cells): IV-1 about 864 s CPU, BU-4 about 527 s.

The truth, F03:

- singles took about 5.1-6.05 s a cell (IV-4 averaged 6.05 s, `B/raw/run.log`);
- couples took about 1.5-1.8× singles in `perf/damping/results/robust_F03_mc100_*.json`:
  - `couple_doc`: 9.98 / 9.98 s;
  - `tests_couple`: 9.64 / 9.89 s;
  - `modest_couple`: 8.56 / 8.88 s;
  - against `modest_single`: 5.66 / 5.75 s.

So I assume about 10 s a married cell and 6 s a single one. "Today" takes 44-53 s a couple's cell. A married setup takes under 30 s (0.21-0.30 s a solve, several solves to settle). Everything runs on 4 workers.

| Pilot item | Arithmetic | Wall |
|---|---|---|
| E1 and the single side grid | 4,420 mc100 cells × about 1.7 s + 364 s1001x1000 cells × about 3.7 s ≈ 8,850 s CPU / 4 | ≈ 37 min |
| Setups | 80 married-type setups (M1, single version, S2, S2-60, S1; 96 with xmax 167) at ≤ 30 s / 4; single setups from the copied cache (else about 4 min) | ≈ 10-16 min |
| M1 replay | 8 × 864 s + 8 × 527 s = 11,130 s / 4 | ≈ 46 min |
| M1 truth F03 | 16 × 20 × 10 s | ≈ 53 min |
| M1 truth "today" | 16 × 2 × 48 s | ≈ 26 min |
| Single versions | replay 16 × 110 × about 1.8 s / 4 ≈ 13 min; truth 16 × 20 × 6 s ≈ 32 min | ≈ 45 min |
| S2 | replay ≈ 870 s / 4 ≈ 4 min; truth BU-4 8 × 20 × 10 s ≈ 27 min, IV-1 8 × 2 × 10 s ≈ 3 min | ≈ 34 min |
| S2-60, S1 | replay 2 × 16 × 6 × 2 s / 4 ≈ 2 min; truth 2 × 16 × 2 × 10 s ≈ 11 min | ≈ 13 min |
| xmax 167 (optional) | | ≈ 3 min |
| Checks E2-E7, E11 | | ≈ 20 min |
| **Pilot total** | | **≈ 4.5-5 h wall** |

### F.7 The full married grid

Every feasible married record gets the full set of F.3, VM1/VM4/VM5 included, whatever the pilot concludes. A variant can then be judged on every spec, including IV-7 (whose label motivates VM1) and BR-7.

| Group | Records | Expectation | Cells |
|---|---|---|---|
| IV-2, IV-3, IV-5, IV-7, BR-7 | 40 | Likely feasible (FR ≤ 0.75) | full set (F.3) |
| SR-2, SR-3 | 16 | Unknown (FR 0.78-0.90; `map/probe_sr2.py` ready, not run) | full set if `Setup` succeeds; else `owl_failed` + maxSpending |
| SR-1, SR-5, SR-7 | 24 | Likely infeasible (FR 1.25-5.55; the single SR-4 funded 38.65-85.03%) | `Setup` + maxSpending probe only |
| vcases couples (Tier 2) | 6 | Feasible (they are regression fixtures) | full set + VM2, VM3, VS1; truth F03; E9 spouse-order re-solves |
| `pension_couple` | 1 | Refused (pension) | none |

Compute, on 4 workers:

| Item | Arithmetic | Wall |
|---|---|---|
| Replay, 40-56 records | 864 s × n / 4 | 2.4-3.4 h |
| Truth F03 | 20 × 10 s × n | 2.2-3.1 h |
| Truth "today" | 2 × 48 s × n | 1.1-1.5 h |
| SR-1/5/7 setups + maxSpending | 24 × about 30 s | ≈ 12 min |
| vcases couples | replay 6 × about 370 cells × 2.2 s × 1.5 (Tier 2 overhead, a guess) / 4 ≈ 30 min; truth 6 × 20 × 10-17 s (couple50 15.7-17.1 s) ≈ 20-34 min; E7 on two couples and the order-swap re-solves ≈ 15 min | ≈ 1.1-1.3 h |
| **Total** | | **≈ 7-9.5 h** |

Running the "today" truth only on the pilot would save about 1.1-1.5 h, but `b_m` would then rest on 16 records. That is a question for the owner.

### F.8 Comparability with the single broad run and the top-up test

The married runs keep these identical to the single runs:

- the 11 scenarios run (`B/run/grid.py:33-35`; plans at `32`); totals pool the 10 distinct ones, as the single reports do (`B/report.md:149`; `B/topup/report.md`, "No new Owl runs");
- the banks mc100 and s1001x1000;
- the two plans, optimized and base;
- the variants V0-V7 with their definitions;
- `Settings` PRIMARY (tol 2e-5, tie 1e-3, bisect 20, fill_rel 0.25);
- the truth configs F03 and "today";
- the success tests;
- the failure classes and bands of D.2, plus `b_m`;
- the plan year 2026, with the cache date pinned to 2026-12-06 as in the top-up run;
- the output JSON schema, with keys added and none removed.

The analysis reuses the broad and top-up analysis scripts, run on a different raw root, so the tables have the same columns.

Pairs to compare:

- **Paired:** each pilot record against its own single version (T6, and the married-or-general test).
- **Unpaired, for context:**
  - IV-1 against IV-4 (money × 0.6, single);
  - BU-4 against BU-1 (money × 1.75);
  - SR-1 against SR-4, both likely infeasible.

`RULES_REV` stays "2026-12-06b" on single cells. Married cells carry `married_rev` = "married1", plus their tier, mapping id (M1, S1, S2, S2-60, single, xmax167) and `date_pin`.

### F.9 Layout

```
married/
  cases/    convert_married.py, catalog_married.py, manifest.json (plan_start_year 2026)
  rules/    copies of B/rules/* (md5 recorded) + Tier 1 edits, variants, counters; rules2.py (Tier 2)
            out/setup_cache/<case_id>.pkl, where case_id carries the arm: IV-1_r3, IV-1_r3@S2,
            IV-1_r3@S2-60, IV-1_r3@S1, IV-1_r3@single, IV-1_r3@xmax167
  run/      grid_married.py (imports the grid lists, adds the VM/VS cells and arms), truth phase copy
  checks/   E1-E11 scripts and out/
  analysis/ table scripts (from broad/topup, re-rooted) and tables/
  raw/      replay/<case_id>/, truth/<case_id>/, run.log
```

A cell's file name is `<plan>__<scenario>__<bank>__<variant>.json` under its case id (`B/rules/run_cell.py:173-177`). Because the arm is part of the case id, arms never overwrite each other's cells or cache, even when they run in parallel.

---

## G. Risks, open questions, and what is and is not confirmed

### G.1 Risks

1. **The date.**
   - The setup cache key holds the full date (`B/rules/cases.py:285`). This is handled by pinning `cases.date` to 2026-12-06 (F.2 step 2).
   - `get_doc` refuses when the year differs from the manifest's `plan_start_year` (`B/cases/load.py:48-55`). `params_from_plan` reads `date.today().year` (`B/rules/replay_base.py:133`), and so does Owl (`owl/plan.py:503`; `owl/tax_federal.py:415`, `464`, `592` and six more). From 2027-01-01 every age shifts by a year, so the work must finish by 2026-12-31. The pilot and the full grid take about 12-14.5 h, shared with the top-up work's CPU lock.
   - A full year pin would need every `date.today` call site patched. That is not confirmed.
2. **Social Security gap years.** Option B under-pays in the years when p1 has claimed and p2 has not: up to -4.04% of lifetime SS for IV-1_r4, with a largest one-year gap of $26,917 for IV-1_r3. BU-4 has gap years in 4 of its 8 draws (r1, r2, r4, r5), each with up to about a third of SS missing (s* ≈ 0.33). This changes the mapping's link to the record, not the replay-versus-Owl comparison.
3. **The pre-65 Medicare gap is doubled:** 3.7-5.1% of the need in year 0 for IV-1, for 3 to 8 years. It is a carried-over convention.
4. **Feasibility.**
   - SR-1, SR-5 and SR-7 are likely `owl_failed`, and SR-2 and SR-3 are unknown.
   - Only IV-1_r3 has been solved.
   - If IV-1_r2 (FR 0.69) or some BU-4 draws (FR up to 0.74) fail, the pilot shrinks, and with it the power of D.4.
5. **The household conversion cap.** It binds often: 21 of 34 years for IV-1_r3. Conversion results then depend on the $100k fixture value. A couple with split pre-tax could convert $200k in Owl. The xmax-167 arm measures this.
6. **Owl's loop noise on couples.** The adapter notes about a 0.7% spread between strategies on a couple's case (`adapter/core.py:20-21`), and both IV-1_r3 solves converged "oscillatory". The truth solves each path once and uses the best iterate, so some rule failures may be Owl noise. `b_m` (D.2) measures this from married data, rather than borrowing the single 0.64%.
7. **Concurrent edits.** The top-up work may still edit `B/rules/rules.py` and `B/run/grid.py`. The married copy is taken only after it ends, and E1 compares against the raw outputs of that final revision.
8. **The RMD quirk.** S2 needs the $1 token; without it, Owl's survivor has no RMD (`owl/plan.py:3085`). The token adds at most a few dollars of noise.
9. **Tier 2 cases.** Two holders bring LP degeneracy between the spouses' identical accounts, so per-person shares can be arbitrary while the household totals are right. Per-person glides also differ: each person glides over their own horizon (`owl/plan.py:2092-2094`, `2153-2159`). Every vcases couple has unequal horizons (`couple_doc` 35/29) and the glide 60/40 to 40/60 (`perf/damping/verify/vcases.py:37`), so their returns differ. So Tier 2's results may depend on which spouse Owl happened to draw from. E9's spouse-order test checks this before any VM2/VM3 result is read.
10. **The Roth retainer.** Owl's maturation rows (`owl/plan.py:3229-3295`) keep the last four years' conversions in the Roth at every age. Neither replay enforces them. When pre-tax runs out within four years of large conversions, the replay can draw Roth money that Owl's truth cannot. That favours the replay and can create "rule funds, Owl fails" paths, while a rule-failure count would miss the effect. V6 and V7 reach Roth earlier than V0, so they are more exposed. VM5 keeps Roth last. `roth_retainer_breach` and the "rule funds, Owl fails" class (D.2) measure the exposure for singles and couples. Singles had only 4 such paths at 0.1% (`B/report.md:49`). If breaches are common there, a sensitivity that limits Roth room to `b_R - F_n` would be the next step. It would be a general rule change, judged on both.
11. **Truth cost.** The truth is about half of the compute.

### G.2 Open questions for the owner

1. Accept M1 as the married mapping: all money with p1, and a household $100k conversion cap?
2. Accept option B for Social Security, and the doubled pre-65 Medicare convention?
3. In Tier 2, for a spouse under 59½ who holds Roth: block their Roth top-up (`roth_early_blocked`), or refuse the case?
4. The survivor arms: death at 85, chi 100% and 60%. Are they the right sensitivities, given that the record has no death?
5. The adoption rule in D.3, in particular item 6. Does a V7-like variant that breaks "Roth last" go to you, as the top-up report recommends?
6. The "today" truth for every married record, or only for the pilot?
7. If `roth_retainer_breach` is common: should the replay respect Owl's Roth floor, which is stricter than the law after 59½, for singles and couples alike?

### G.3 Not confirmed

- That any married record other than IV-1_r3 solves at its need: in particular IV-1_r2, BU-4 and SR-2/SR-3. No solve was run for this design.
- The married compute per cell. The replay assumes the single cost, the truth assumes the vcases couples' cost (10 s), and Tier 2's overhead (1.5×) is a guess.
- The power estimate (D.4). It applies single rates by funded ratio to couples.
- `medicareMonths` was checked only for 15 January births (the record mapping). The vcases include births on the 1st (Sam, Dana).
- That `pension_couple`'s pension reaches `piBar_in` and trips the refusal. A build-only check cannot see it (`owl/plan.py:2851`).
- That a date pin catches every `date.today()` call in Owl and the adapter. Only the cache key is pinned here; the year still comes from the clock.
- That the copied broad setup cache keys match: they also hold the document hash and the owlplanner version.
- The source of the S2 mean-path gap: $506.64 on the taxable withdrawal in year 29, and $1,295.77 more deposits (C.2).
- The exact values of `spousal_surplus_deposit_fraction = 0` and `surviving_spouse_spending_percent` in the converter. The sibling's `probe_plan.py` used them and the solve read eta = 0.0 (`probe_plan.json`), but the beneficiary-fraction key was not exercised.

### G.4 Confirmed since the first draft

- `withSSAges` defaults to "fixed" in Owl (`owl/plan.py:4118`, `4123-4124`, `5633`). The adapter drops None-valued options before the solve (`adapter/core.py:159-162`), so the `withSSAges: None` it passes on paths (`337`, `340`) is removed. Claim ages stay at the case values in the plan and on paths.
- The top-up report exists (`B/topup/report.md`, written 2026-12-07 02:54). It sets no numeric adoption test. Its recommendation depends on what "Roth last" means to the owner. D.3 is checked against its numbers.
- The S2 timeline on IV-1_r3 (`map/rv_rule_probe.json`):
  - horizons [24, 34], n_d 24, so 10 survivor years;
  - the holder switches exactly at n_d;
  - the survivor's pre-tax withdrawal equals `rho_in[1]·b`;
  - the need is funded every year on the mean path.
- G_n sits on a bracket edge, within about one cent, in 10 of IV-1_r3's 11 interior-conversion years (`map/rv_rule_probe.json`). Hence the tolerance in VM1.

---

## Review log

Each issue was checked against the source cited in it, and against the files named in the verdict. All 32 were found to hold, in whole or in substance. Where only part of a fix was taken, the reason says so. Severity and section are as the reviewer gave them.

| # | Severity | Issue (short) | Verdict | Reason and change |
|---|---|---|---|---|
| 1 | major | Owl's Roth maturation floor applies at every age, not only under 59½ | fixed | Confirmed: `owl/plan.py:3243-3247` (docstring), `3263` (no age test), `3043` (always added). Only the early-withdrawal rows are age-gated (`3322`). The A.3 Roth row, the A.6 Tier 2 guard and G.1.10 are rewritten. Added the `roth_retainer_breach` counter (B.5), E11, and "rule funds, Owl fails" for every variant (D.2), plus owner question G.2 Q7. One detail was not taken: VM5 keeps Roth last, so it is not more exposed than V0. Only V6 and V7 are. The single replay has the same gap, so the counter runs on single cells too. |
| 2 | minor | A.6 survivor guard gives the wrong reason | fixed | Confirmed: the early rows end at n_d (`owl/plan.py:3322`, docstring `3316-3318`); the penalty is per person (`3893`). Reason reworded; guard kept. |
| 3 | minor | age_gap_couple attributed to the wrong guard | fixed | Confirmed in `map/vcases_couples.json`: n595 [0, 6], n_d 13. C.5 now attributes it to the Tier 2 "under 59½ holding Roth" guard and the per-person penalty. `couple_doc` is noted too. |
| 4 | minor | S1 isolates no SS step-up | fixed | Confirmed: survivor SS is max(own, survivor benefit) (`owl/socialsecurity.py:811-815`), and option B gives `s_owl ≤ 0.5` for IV-1 and BU-4. S1 relabelled in C.4. E4 checks that `zeta_in[0]` is unchanged and `zeta_in[1]` is 0 from n_d. |
| 5 | minor | S2 survivor years are always 10 | fixed | Confirmed: horizons = yob + expectancy - thisyear + 1 (`owl/plan.py:504`), and `planning_year = birth_year + 95` in all 96 draws. C.4 states 10. n_d is 24-26 for IV-1 and 16-19 for BU-4. |
| 6 | minor | A.4 0.011% contradicts the probe | fixed | Confirmed in `probe_ss.json`: IV-1 up to 0.021%; all draws -0.009% to 0.046%. A.4 and E2 now use 0.05%. |
| 7 | minor | BU-4 gap in all 8 draws is wrong | fixed | Confirmed: `years_p1_claimed_p2_not` is 0 in r0, r3, r6 and r7. G.1.2 and A.4 now say 4 of 8 (r1, r2, r4, r5). |
| 8 | minor | The record's claim factor is a ratio, 1 without override | fixed | Confirmed: `mcc/project.py:89-90`. The claim in A.1 and the A.6 bullet are dropped. A.1 explains the ratio. |
| 9 | minor | E7: the adapter pins conversions only; owl_pinned.py pins person 0 only | fixed | Confirmed: `adapter/core.py:28-30`, `283-299`; `B/rules/owl_pinned.py:26-31`, `47-48`. E7 rewritten (see #12). B.1's "Owl pins" line corrected. |
| 10 | minor | withSSAges default can be confirmed | fixed | Confirmed: `owl/plan.py:4118`, `5633`; `adapter/core.py:162`. Moved to G.4, and cited in the A.2 table. An erratum was appended to `map/married_specs.md`. |
| 11 | major | VM1's bracket is undefined when G_n sits on an edge | fixed | Confirmed in `map/rv_rule_probe.json`: 10 of 11 interior-conversion years are within $0.008 of an edge, on both sides. The edges come from the bracket bounds at `owl/plan.py:3096-3099`. D.1 defines `head_n` with a $1 (real) tolerance and uses it in VM1, VS1, T1 and the new counter. Each cell reports the counts. |
| 12 | major | E7 cannot run as written | fixed | Same evidence as #9; no variant runs without the top-up (`rules.py:638-650`). E7 is now the single check (c), generalised: pin on the holder h(n), the non-holder at 0, solve maxSpending on the plan's rates, within about $25 of the need. Runs on M1, S2, and two Tier 2 couples. The `_wl` and `myRothX_in` pins are extended to (i, j, n), and Medicare is seeded as in `owl_pinned_hsa.py`. |
| 13 | minor | E3/E8 bars stricter than the single replay achieves | fixed | Confirmed: single gaps of $6,016.68 and heirs 0.533% (`B/rules/replay_report.md:236-271`); `share(1.0, 1.0)` = 0 (`rules.py:99-100`); the fill tolerance is min($0.50, 0.25·2e-5·need) (`rules.py:603`, `979`). E3 now uses the single bars. E8 uses $0.01 on M1 only and the tie band on S2. |
| 14 | minor | E1's "identical except wall_s" fails for unrelated reasons; the Params test can be vacuous | fixed | Confirmed: the stored V1 cell lacks `topup_pretax_in_room`; `setup_from_cache`, `setup_s` and `rules_rev` are written per cell (`run_cell.py:48`, `85`, `137`, `212`); bare imports (`cases.py:32`, `rules.py:68`). E1 now reuses `a_v0_regression.compare` with those keys skipped and the new keys allowed. RULES_REV is kept on single cells. Modules are loaded under distinct names. |
| 15 | minor | The bit-identity argument ignores the VM branches | fixed | Confirmed: the cap and top-up are hard-wired (`rules.py:801-838`); `TOPUP_MODES` has two modes (`635`); `Params` has no MAGI field. B.3 now lists every edit. E6 and E1 run on single cells after the variant code lands. The MAGI field goes on `RuleParams`, not `Params`. |
| 16 | minor | Year does not take person-indexed state | fixed | Confirmed: `rules.py:166`, `186`, `190`, `219-220`, `233-234`, `1047-1056`. B.4 now specifies a `Year2`. E5 tests P = 2 and P = 3. |
| 17 | minor | Per-person HSA rooms double-count the household cap; slot A defined two ways | fixed | Confirmed against `owl/plan.py:3524-3536` and `rules.py:821`. The HSA group room is now `min(Σ room_i3, cap3 - Σ w_base_i3)`, split pro rata. Slot A is filled penalty-free persons first, then pro rata. This is latent: no vcases couple holds an HSA. |
| 18 | minor | VM4 reads future thresholds; the top-up can undo it | fixed | Confirmed: `owl/tax_federal.py:383-394`, `replay_base.py:202-207`, `rules.py:813-838`. VM4 now uses `g_n·(1 + i_n)(1 + i_{n+1})` at the plan's expected inflation. The undo is counted (`irmaa_guard_undone`). One part was not taken: limiting the top-up's pre-tax slot to the MAGI room would put Roth ahead of pre-tax, against the owner's Roth-last preference. |
| 19 | minor | T1/T2 cannot be computed from the planned outputs | fixed | Confirmed: counters keep only per-path totals and by-year totals pooled over paths (`rules.py:721-756`), and there is no IRMAA tier output (`run_cell.py:99-124`). New tracking counters `income_cap_cut_headroom` and `irmaa_tier_above_plan` give per-path years and dollars (B.5). T1 and T2 are restated as formulas over stored fields. |
| 20 | minor | Arms would overwrite M1 cells and the cache | fixed | Confirmed: `run_cell.py:173-177`, `cases.py:285-286`. Each arm gets its own case id (`<record>@S2`, `@S2-60`, `@S1`, `@single`, `@xmax167`), used in the cache path, the raw root and every cell head (C.4, F.9). |
| 21 | blocker | The setup favours "no refinement needed" | fixed | Confirmed: IV-4 had 7 rule failures in 16,000 paths (0.044 per 100); BU-1 had 304 (`B_class_by_case.csv`). Under the old rule, V7 on singles (0.76 per 100) would fail. Changes:<br>- BU-4 joins the pilot (F.1), with a power estimate (D.4);<br>- VM1/VM4/VM5 run on every feasible married record, whatever the pilot says (F.7), and on the 52 single cases;<br>- the absolute 1-per-100 bar is replaced by a paired binomial test, a 25% relative cut and a record-cluster CI (D.3);<br>- the rule was checked on the single top-up data: V7 passes items 2-5 and is held back only by "Roth last". |
| 22 | major | The VM variants are not married-specific; T6 is unpaired | fixed | Each pilot record also runs as a single household (`@single`; the converter accepts all 96 that way, `married_specs.md:30`). The VM variants run on the 52 single cases using the stored truth. T6 is now paired. A variant counts as married only if the married-minus-single effect has a CI excluding 0; otherwise it is judged as a general rule change (D.3). |
| 23 | major | Failure classes and band not stated; no married recalibration | fixed | Confirmed against `B/report.md:129-132`, `34`, `36`, `663-664`, and the top-up report's section B. D.2 now states the three classes, the 0.1% main band with 0.2/0.31/0.64%, and a married band `b_m` from F03-versus-today gaps and "rule funds, Owl fails" misses. Item 5 of the adoption rule is now a replay-only direction check, and item 3 is in failure-rate points. |
| 24 | major | T1, T2 and T4 have no stored fields | fixed | Same evidence as #19, plus no per-spouse `rmd_over_cap`. Added `rmd_over_cap_p1/p2` (Tier 2) and the counters of #19. E6 covers them. Every trigger is now a formula over stored fields (D.1). |
| 25 | major | VM1 definition swings on LP round-off | fixed | Same as #11. The tolerance is written down before any run, and each cell reports how many plan-years VM1 can change. |
| 26 | minor | Pooling 11 scenarios double-counts healthcare stress | fixed | Confirmed: `B/report.md:149`. Totals pool 10 scenarios. faster_healthcare_costs gets no F03 truth (20 truth cells per record, not 22). Its replay cells stay for schema parity. |
| 27 | minor | VM4 is V0 on the base plan | fixed | Confirmed: the base plan converts nothing (`cases.py:191-193`, `rules.py:115`); V4 handles this with `optimized_only` (`rules.py:644`). VM4 is now `optimized_only`, with 11 cells per record. |
| 28 | minor | Replay cost underestimated; E1 and the single setups not budgeted; 40 should be 44 | fixed | Confirmed from the stored `wall_s`: IV-4 mc100 1.78/2.23 s, s1001x1000 4.82/5.42 s; BU-1 1.24/1.49 s and 2.56/2.87 s. F.6 is re-based on these. E1, the single side grid and the setups are budgeted. The arm cell counts were redone with the new arm design, which no longer has the 40-cell arm. |
| 29 | minor | The date-keyed cache breaks at midnight | fixed | Confirmed: `cases.py:285`, `replay_phase.py:48`, `truth_phase.py:105-106`, `run_topup.py:33-39`. F.2 step 2 pins `cases.date` to 2026-12-06 for every married phase and for E1, and records `date_pin`. The pin also lets the broad setup cache be reused. |
| 30 | minor | The survivor arms lack power and a candidate variant; E3 tolerance; 10 years | fixed | S2 now runs in full on BU-4 (F.4). VS1 is drafted as the survivor candidate (D.1). The probe's $506.64 S2 gap must be traced before the S2 cells (C.2, F.2 step 6). E3 uses the single bars. Survivor years are 10 (#5). |
| 31 | minor | VM5 is conditional and belongs on singles; the top-up report exists | fixed | Confirmed: IV-4's V7 change was 0.00/-0.01 points; the top-up report was written at 02:54, before this design. VM5 is now unconditional, on singles and couples (F.3, F.4). G.4 cites the report's conditional recommendation. |
| 32 | minor | Tier 2's VM2/VM3 may reflect Owl's arbitrary split; G.1.9 is wrong on glides | fixed | Confirmed: per-person glides over each person's own horizon (`owl/plan.py:2092-2094`, `2153-2159`); unequal horizons in every couple; the glide 60/40 to 40/60 (`vcases.py:37`). E7 now runs on two two-holder couples. E9 adds a spouse-order re-solve test that gates any VM2/VM3 reading. G.1.9 corrected. |

Totals: 32 fixed, 0 rejected. Partial fixes are #1 (VM5's exposure) and #18 (no limit on the top-up).

Notes outside this file: corrections were appended to `map/owl_married.md` (the Roth maturation claim, #1) and to `map/married_specs.md` (the `withSSAges` default, #10).

**Tier 2 audit round 1 (2026-12-07; verdicts in `checks/out/tier2_audit_round1.json`).**
- E9's spouse-order test cannot show what this table claims for it. Owl's reversed solves mirror the per-person conversions, every couple's eta is 0.5 and `rules2` is symmetric in the person index, so the test covers code symmetry and Owl's withdrawal split only. `checks/e9_split_probe.py` adds Owl plans with a different per-person split of the same household conversions; VM2/VM2r/VM3 are read as robust to Owl's split only where both pass, and as conditional on it otherwise.
- The spouse-order gate's heirs band, 1e-3 × max(heirs, need), is an analysis choice. The tie band above (1e-3 × need) is reported next to it.
- T4 clause (a) is computed on years before n_d, each `rmd_over_cap` path-year counted once for the spouse with the larger RMD (`rmd_over_cap_lead_p<k>`), with the dollar split (`rmd_over_cap_pre_nd_p<k>`) beside it. `rmd_over_cap_p<k>` counts a year for both spouses when both have RMDs.
- T3 is reported before the cap (this table's definition) and after the same year's income cap (`xmax_other_room_net`); VM2 also stores `vm2_net_added`.
- VM2 moves conversions into a spouse whose Roth the plan draws by shares, so it raises `roth_retainer_breach` (G.1.10 expected this from V6 and V7 only). The retainer is reported for every variant and next to each adoption row, and VM2r (VM2 moving only into a spouse with no planned Roth draw in the next four years) is the sensitivity.
- b_m for the couples is the larger of the records' b_m and the couples' own two terms; every Tier 2 cell carries Owl's loop convergence and its largest gap to the exact formulas, and non-monotonic plans are flagged.
- Results (mc100 base, optimized plans; the split-probe part corrected in Tier 2 audit round 2, below). The split probe does not pass, so VM2/VM2r/VM3 are read as conditional on Owl's per-person split and cannot be adopted while it fails. VM2 adds retainer breaches on 5 of 6 couples; VM2r blocks 86% to 100% of VM2's moves, adds no net conversion and gives V0's results.

**Tier 2 audit round 2 (2026-12-07; verdicts in `checks/out/tier2_audit_round2.json`).**
- The round-1 split probe tried only moves of 50% and 100% of the possible conversion move between spouses. Its cost was close to linear in the move, so smaller moves had to land inside the plan's 0.1% gap: its "split determined" label described the steps tried, not Owl's optimum. The probe now also tries 25%, 10% and a step sized to half the gap (a tenth of that when still outside). Every couple then has an equally good split (couple_doc only at a 0.33% step), and the probe fails on all six.
- On the equally good splits, success did not change on any path for V0, VM2, VM2r, VM3 or any other variant except V5 (one path on big_ira_couple) and V6 (one or two paths on couple50). Rule failures at 0.1% (against Owl's F03 truth for each couple's optimized base cell, which does not depend on the plan's split) kept the same count on every equally good split for every variant on all six couples, except V5 on big_ira_couple (0 on the original, 1 on three of four splits) and V6 on couple50 (1 on the 25% split only). Heirs did not hold: V0's per-path heirs agree with the original's within the heirs-relative band on 22% to 86% of paths (the bar is 99%), with gaps up to 6.5% of a path's heirs and $34.7k at most. VM2's and VM3's paired median-heirs effects against V0 change size between equally good splits and change sign on couple50 (VM2: -$1,361 on the original, +$61 and -$352 on the 25% and 10% splits).
- Owl's re-solve with the same split (the control) moves V0 and each variant together: their paired median-heirs effects change by at most $6. The control cannot size the variant effects, so the round-1 argument that VM2/VM3's heirs differences are "within re-solve noise" is dropped.
- Reading: Tier 2 success and rule-failure counts are robust to Owl's per-person split (V5 and V6 apart); heirs-level figures (median heirs, adoption item 4) of every Tier 2 variant are conditional on it (`analysis_t2/tables/T2_summary.json`: heirs_split_reading, and item4_split_sensitivity on each adoption row).
- Adoption rows: trigger_fired is the trigger alone. VM2, VM2r and VM3 carry gate_passed (the spouse-order gate and the split probe), and adopt needs the trigger, the gate and items 2-6. With the probe failing they cannot be adopted; T4 fires, so VM3's trigger reads true. The gate changes no outcome on the full Tier 2 grid: T3 does not fire (VM2, VM2r), and VM3 also fails item 2 at 0.1% (1 path fixed, 6 caused) and at b_m.
- The retainer and "rule funds, Owl fails" columns next to each adoption row compare the variant with V0 on the same cells (VM2, VM2r and VM4: the optimized plan only) and the same paths.
- The couples' truth driver holds the CPU lock in batches of up to 300 s (`run/truth_tier2.py --lock-batch`, driver `run/run_tier2_truth.sh`); per-cell locking had waited up to 15 minutes for each 7-13 second cell (28 of 120 F03 cells in an hour). With the couples' truth complete (F03 120 of 120 cells, 'today' 12 of 12), b_m term 1 is measured: Owl F03 and 'today' differ by at most 0.28% of the need (modest_couple, optimized plan, path 83) with no success flips; term 2 has no paths, so the couples' b_m stays at the records' 0.44%.
