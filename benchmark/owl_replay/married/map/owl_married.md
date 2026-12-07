# Owl's two-person model, mapped for a year-by-year replay

Read-only map, written 2026-12-07. Nothing under `replay_scope/broad`, `integrate/` or the repo was
edited. Two small probes live next to this file. Both are read-only and use `PYTHONDONTWRITEBYTECODE=1`.

- `probe_ss.py` writes `probe_ss.json`. It draws the 96 married records (8 per married spec, using `catalog.py`'s
  seed rule) and runs Owl's pure Social Security function on each one. It runs no solve.
- `probe_plan.py` writes `probe_plan.json`. It builds one married case (IV-1_r3) through the adapter and
  solves it once, deterministically, under `perf/cpu.lock`. The solve took 1.02 s. It also builds a
  "both live to 95" variant without solving it. `probe_plan_nosolve.json` is the same build-only run, made
  while the lock was held.

Where the paths start:

- `owl/` = `integrate/.venv/lib/python3.13/site-packages/owlplanner/`
- `adapter/` = `integrate/src/analyst_agent/engines/owl/`
- `rules/` = `replay_scope/broad/rules/`
- `mcc/` = `integrate/benchmark/mccheck_lite/`

## Bottom line

1. **The record never models a death, and Owl can do the same.** If both people's last calendar year is
   `planning_year`, Owl has no survivor phase. The first death is placed past the plan (`n_d = N_n`), the
   couple files jointly every year, and the spending profile never drops. There is no survivor benefit,
   no account transfer and no partial bequest (`owl/plan.py:518-525`, `owl/spending.py:57-58`,
   `owl/socialsecurity.py:508-514`). This was confirmed on IV-1_r3: `n_d = N_n = 34`, `i_s = -1`, joint
   filing in the first and last year.
2. **One person can own every account.** Put all accounts with p1, give p2 zeros, and set
   `spousal_surplus_deposit_fraction` to 0. Owl then never moves money in p2's accounts. In the solved
   IV-1_r3 plan, p2's withdrawals, conversions, deposits and balances are exactly 0 in every year.
   The record says p1 owns `balance_pre`; the other balances are household totals with no owner.
3. **Under that mapping (M1 below) the replay needs no per-spouse rule.** The single replay works as it is
   with household parameters: married brackets and deductions, a 65+ addition for each spouse, two
   Medicare premiums, and the two Social Security streams added together. Only `params_from_plan` needs to
   change: its single-person assertion and two index-0 reads (`zeta`, `med_frac`). Everything else it reads
   from index 0 is p1's, and that is correct because p1 holds everything.
4. **Social Security cannot be copied exactly.** Owl adds a spousal top-up automatically and has no switch
   to turn it off. Option A, each person's own PIA, overpays p2 whenever p2's share is below a threshold
   s* (0.287 to 0.333 across the draws). That is 67 of the 96 drawn records, including all 8 BU-4
   records, whose share is fixed at 0. Option B forces p2's share up to s* and keeps the household total.
   It matches the record within 0.05% a year once both have claimed. The rest of its gap sits in the up
   to 4 years when p1 has claimed and p2 has not (section 6).
5. **The gap before 65 doubles for a couple.** Owl charges no Medicare premium before 65, and the need
   is set net of two base premiums. Each spouse under 65 leaves the need one base premium
   ($2,434.80 today) below the record's.

## 1. Accounts for two people

- **Every account is held per person.** The balance variable `b` is indexed (person i, account j, year n), with
  n running to N_n. Withdrawals `w` are (i, j, n), conversions `x` are (i, n) and deposits `d` are (i, n).
  Spending `g`, the surplus `s` and the Medicare premium `m` are household variables, one per year
  (`owl/plan.py:2962-2974`). Opening balances come from per-person lists (`owl/plan.py:1802-1818`;
  `owl/config/plan_bridge.py:63-75`). Account index j: 0 taxable, 1 pre-tax, 2 Roth, 3 HSA.
- **Conversions move money inside one person.** Person i's conversion leaves i's pre-tax account and lands
  in i's Roth, net of the opportunity cost `xnet` (`owl/plan.py:3840-3843`).
- **Deposits go only to a person's own taxable account.** While both spouses are alive, the split is
  `d_0n = (1 - eta) s_n` and `d_1n = eta s_n`. The default eta is 0.5 for a couple (`owl/plan.py:542`).
  After the first death everything goes to the survivor (`owl/plan.py:3796-3805`,
  `setSpousalDepositFraction` at `owl/plan.py:905-935`). eta can also be "optimize"
  (`owl/plan.py:3783-3795`). The adapter allows that setting, but a replay should not use it.
- **The cash-flow row is the household's.** It sums every person's withdrawals and Social Security
  against one spending `g_n` (`owl/plan.py:3861-3918`; the household's Social Security enters at `3882`). The taxable-income row likewise sums every
  person's pre-tax withdrawals, conversions and taxable yield (`owl/plan.py:3930-3973`).
- **The conversion cap is per person, not per household.** "Apply the cap per individual"
  (`owl/plan.py:3412-3418`). Two pre-tax owners could convert up to 2 × xmax in a year between them.
  Conversions are also zero in each person's own last two years alive (`owl/plan.py:3459-3464`).
- **A person with no pre-tax money cannot convert.** The row `w[i,1,n] + x[i,n] <= b[i,1,n]` holds for
  each person and year (`owl/plan.py:3512-3522`). Nothing flows into a retiree's pre-tax account except
  the spouse's pre-tax account at the first death (`owl/plan.py:3845-3858`). Probe: p2's largest
  conversion is 0.0.
- **The 10% penalty and the Roth rules are per person.** The penalty applies to i's pre-tax withdrawals
  before i's 59½ year (`owl/plan.py:3893`, `n595` at `owl/plan.py:510-512`). Roth seasoning
  (`owl/plan.py:3229-3295`) and the early-withdrawal basis rows (`owl/plan.py:3297-3330`, which stop at
  `n_d`) are per person too. Every married p1 is at least 60 in 2026, so p1 has no such years. A p2 who
  holds no money is unaffected.

## 2. The first death

- **When and who.** `horizons = yob + life_expectancy - thisyear + 1` (`owl/plan.py:504`), and
  `N_n = max(horizons)`. If the two horizons differ, `n_d = min(horizons)`, `i_d` is the person with that
  horizon and `i_s` is the other one. If they are equal, `n_d = N_n`, `i_d = 0` and `i_s = -1`
  (`owl/plan.py:518-525`). "All passings are assumed at the end" of the year (`owl/plan.py:502`). So
  `i_d` lives through all of year `n_d - 1` and is gone in year `n_d`. Life expectancy is a fixed input;
  nothing is drawn per path.
- **After the death the deceased's variables are fixed at 0.** From `n_d` on, `w`, `x` and `d` for `i_d`
  are 0 (`owl/plan.py:3220-3226`).
- **Accounts pass to the survivor at the end of year `n_d - 1`.** The deceased's own carryover row is
  zeroed (`fac1 = 0`, `owl/plan.py:3823-3826`). The survivor's row for each account j receives `phi_j`
  times the deceased's end-of-year balance in the same account type j. That balance is after the
  deceased's last withdrawals, deposit and conversion, and after that year's growth
  (`owl/plan.py:3845-3858`). Pre-tax goes to the survivor's pre-tax, Roth to Roth, HSA to HSA and taxable
  to taxable.
- **Beneficiary fractions.** `phi_j` defaults to [1, 1, 1, 1] (`owl/plan.py:544`), so nothing leaves the
  household. `setBeneficiaryFractions` is at `owl/plan.py:1041-1063`, and the config key is
  `savings_assets.beneficiary_fractions` (`owl/config/plan_bridge.py:86-88`).
- **The partial bequest.** It is `(1 - phi_j)` of the deceased's end-of-year-(n_d-1) balances. The heirs'
  rate applies to pre-tax and HSA money, and the result is reported in today's dollars of year `n_d`
  (`owl/plan.py:7725-7750`). Its objective weight is `PARTIAL_BEQUEST_WEIGHT = 0.01`, used only when
  some `phi_j < 1` (`owl/plan.py:174`, `4932-4965`). The adapter refuses a weight above that
  (`adapter/case.py:313-317`).
- **Filing status switches in year `n_d`.** The couple files jointly while `n < n_d`, which includes the
  year of the death, `n_d - 1`. From `n_d` they file single (`owl/tax_federal.py:1169-1177`;
  `taxParams` at `owl/tax_federal.py:1081-1092`). The same index drives the Social Security taxability
  thresholds, the capital-gains brackets, NIIT, the payroll tax and the senior bonus threshold
  (`owl/tax_federal.py:324`, `536`, `1186`, `1213`, `1128-1134`).
  - The variant where both live to 95 shows it: p1 is born in 1964 and p2 in 1965. p1's last year is
    2059, `n_d` = 34, and the first single year is 2060.
- **The IRMAA table switches two years later.** The joint IRMAA table applies while
  `n - 2 < min(horizons)`. So the single table starts in `n_d + 2` (`owl/tax_federal.py:350-363`, rule at `363`).
- **Spending drops in year `n_d`.** `xi[n_d:] *= chi` (`owl/spending.py:57-58`, smile profile `66-69`).
  chi defaults to 0.60 (`owl/plan.py:531`) and is set from `surviving_spouse_spending_percent`
  (`owl/config/plan_bridge.py:234-241`). Because `netSpending` fixes `g_0`, the need after the death is
  `chi × netSpending` in real terms (`owl/plan.py:3921-3928`, `xiBar_n` at `owl/plan.py:2850`).
- **Medicare and RMDs stop for the deceased.** Their Medicare months are 0 from `n_d`, because
  `medicareMonths` stops at `horizons[i]` (`owl/tax_federal.py:428`). Their RMD rows run only while
  `n < horizons[i]` (`owl/plan.py:3086`).
- **When both end in the same calendar year there is no survivor phase.** All of these hold
  (`owl/plan.py:3785`, `3822`, `3845`, `4944`, `7726`; `owl/spending.py:57`; `owl/socialsecurity.py:508-514`;
  `owl/tax_federal.py:1175-1177`, `363`):
  - `n_d = N_n`;
  - no transfer row and no partial bequest;
  - joint filing in every year;
  - chi has no effect;
  - no survivor Social Security;
  - the IRMAA table is joint in every year.

  The bequest is the sum of both people's final balances (`owl/plan.py:7811-7818`).

## 3. RMDs

- **Each person's RMD uses their own age and their own pre-tax balance.** The row is
  `w[i,1,n] >= rho_in[i,n] × b[i,1,n] - QCD` for `n < horizons[i]` (`owl/plan.py:3084-3093`).
- **Rates.** `tax_federal.rho_in` sets the start age by birth year: 73 for 1951-1959, 75 from 1960. It
  uses the IRS Uniform Lifetime table (Table III), or Table II (Joint and Last Survivor) when the spouse is
  more than 10 years younger and still alive (`owl/tax_federal.py:1221-1275`). The married specs' spouses
  are 0 to 4 years younger (`SKILL.md:257`), so Table III applies.
- **Quirk: the RMD row exists only if the person started with pre-tax money**
  (`if self.beta_ij[i, 1] > 0`, `owl/plan.py:3085`). The survivor's pre-tax account absorbs the
  deceased's (spousal rollover, `owl/plan.py:3845-3858`), and the survivor's own rate then applies to the
  combined balance. But a survivor who started with no pre-tax money of their own has no RMD row at all.
  The inherited pre-tax money then has no RMD in Owl. "Inherited IRA / beneficiary RMDs are not modeled"
  (`owl/plan.py:3082`; `owl/tax_federal.py:1239`). This does not arise under M1, where nobody dies.
- **Under M1 only p1 has RMDs.** That matches the record, where the RMD comes only from p1's pre-tax
  account (`mcc/project.py:170`). In the probe, p2's `rho_in` is non-zero from 2040, but p2 has no RMD
  row because p2's starting pre-tax balance is 0.

## 4. Taxes for a couple

All numbers are in 2026 dollars and are indexed by Owl's inflation path unless stated otherwise.

| Item | Married filing jointly | Single | Where |
|---|---|---|---|
| Standard deduction | $32,200 | $16,100 | `owl/tax_federal.py:107` |
| Extra deduction at 65+ | $1,650 per spouse aged 65+ | $2,050 | `owl/tax_federal.py:110`, `1095-1097` |
| Senior bonus (through 2028) | $6,000 for each person 65+, minus 6% of MAGI above $150k | above $75k | `owl/tax_federal.py:266-268`, `1098-1100`, `1115-1137` |
| Brackets | MFJ row | single row | `owl/tax_federal.py:47-52`, `1088-1092` |
| 0% / 15% / 20% capital gains | $98,900 / $613,700 | $49,450 / $545,500 | `owl/tax_federal.py:116-121` |
| NIIT threshold (not indexed) | $250k | $200k | `owl/tax_federal.py:243`, `1180-1193` |
| Social Security taxability thresholds (not indexed) | $32k / $44k | $25k / $34k | `owl/tax_federal.py:273-274`, `284-347` |
| First IRMAA tier | $218k | $109k | `owl/tax_federal.py:55-60` |

- **Who counts in each year.** Only people still alive (`souls`) count toward the 65+ additions and the
  senior bonus. The deceased is removed at `n_d` (`owl/tax_federal.py:1083-1085`). Owl's birth-year
  convention moves a 1 January birthday back a year (`owl/tax_federal.py:1036-1048`). A birthday on
  15 January, as the converter uses, is not affected.
- **Social Security taxability uses the household.** The provisional-income test takes the household's
  total benefit, `ss_n = sum_i zetaBar_in` (`owl/plan.py:7511-7514`), and the year's filing status.
- **Medicare is charged per person.** Each person pays for their own months of coverage. Coverage starts
  in the month of their own 65th birthday, the first year is prorated, and it stops at their own horizon
  (`owl/tax_federal.py:397-434`). Each covered person pays the Part B base premium plus the Part B and D
  IRMAA surcharges of the household's tier. The tier is set by the household's MAGI two years back, and
  `prevMAGI` covers years 0 and 1 (`owl/tax_federal.py:578-615`, called at `owl/plan.py:7557`).
  - So a couple at tier k pays twice one person's tier-k premium.
  - The IRMAA thresholds stay joint until `n_d + 2` (section 2).
  - Probe, IV-1_r3: `M_n` is 0 in 2026-2028. In 2029 it is $2,645 (p1 only). From 2030 it is
    $5,438 (both).
- **The record's own simulator does the same.** It charges the IRMAA surcharge × `n65`
  (`mcc/project.py:188-189`), uses MFJ for married records (`mcc/project.py:74`) and gives the extra 65+
  deduction per person (`mcc/tax.py:65-67`).

## 5. HSA

- **The medical cap is a household cap.** It reads `sum_i w[i,3,n] - m_n <= M_n + other_medical_n`
  (`owl/plan.py:3524-3536`). `M_n` is the household's Medicare premium. `other_medical_k` is one
  household amount in today's dollars (`setMedicalExpenses`, `owl/plan.py:1885-1907`), grown by medical
  inflation (`owl/plan.py:3029`).
  - It does not change at the first death. After `n_d`, `M_n` counts only the survivor's premium.
- **Each person owns their own HSA.** The balance is `b[i,3,n]`, opened from `hsa_savings_balances`
  per person (`owl/config/plan_bridge.py:63-75`). At the first death it passes to the survivor's HSA
  with `phi_j[3]`, default 1 (`owl/plan.py:544`, `3845-3858`). At the end of the plan, heirs pay the
  heirs' rate on it (`owl/plan.py:7815`).
- **For a married record.** Use `other_medical_expenses = health - 2 × B0`, where B0 = $2,434.80 is
  one person's base Part B plus Part D premium (`owl/tax_federal.py:69`, `77`). The cap is then right once
  both people are on Medicare. Before 65 the cap is lower than the record's real non-premium health costs,
  just as for a single person (`broad/cases/convert_report.md`, "Known gap before 65").

## 6. Social Security

**What Owl computes** (`owl/socialsecurity.py:679-817`):

- **Own benefit.** Each person's benefit is `PIA_i × own factor × 12`. It is paid from the month after
  the claim (`_payment_start` at `381-393`), so the first year is a partial year. It stops at the
  person's horizon (`771-779`).
- **Spousal top-up.** It is automatic for any couple, and nothing in the plan, the config or the solver
  options switches it off.
  - The gate is `if N_i == 2 and spousalBenefits[i] > 0` (`781-788`), where
    `spousalBenefits[i] = max(0, 0.5 × PIA_j - PIA_i)` (`241-281`, formula at `277`).
  - Payment starts the month after the later of the two claims (`_add_spousal_benefit`, `396-424`).
  - The factor is `getSpousalFactor` at person i's age on that date (`334-378`): 25/36 of 1% off per
    month for the first 36 months before FRA, then 5/12 of 1%, with no increase after FRA.
  - Any delayed credits in i's own benefit are subtracted from the top-up (`784`, `420`).
  - The top-up ends at the first death (`786`).
  - After FRA, p2 therefore receives `max(PIA2 f2, 0.5 PIA1)` a month. Before FRA, p2 receives
    `PIA2 f2 + (0.5 PIA1 - PIA2) fsp2`.
- **Survivor benefit** (`compute_survivor_stream`, `565-676`).
  - **Amount.** The deceased's PIA × max(1, their own factor) × the survivor factor. The survivor
    factor runs from 71.5% at 60 to 100% at the survivor FRA (`210-238`; survivor FRA at `177-207`).
  - **Cap when the deceased claimed early.** The amount is capped at the larger of the deceased's own
    reduced benefit and 82.5% of their PIA (`629-637`).
  - **If the deceased had not claimed**, the base is the PIA plus any delayed credits earned up to
    death (`638-646`).
  - **Start.** `survivor_claim_age` can be `"immediate"` (the default), `"FRA"` or an age. The benefit
    never starts before 60 or before the death (`474-496`). Owl pays the full year `n_d` when
    entitlement starts at the death (`651-659`).
  - **Survivor's total.** From `n_d`, the survivor receives the larger of their own benefit and the
    survivor benefit each year (`812-815`).
  - **Config key.** `fixed_income.social_security_survivor_claim_age`
    (`owl/config/plan_bridge.py:108`).
- **Couple example.** In the both-to-95 build of IV-1_r3, the survivor's stream in 2060 is $70,606.
  That is p1's own benefit at 70, PIA $4,745 × 1.24 × 12, and it replaces p2's own $28,480.

**What the record pays** (`mcc/project.py:89-95`, `157-168`):

- p1 receives `(1-s) × ss_income` and p2 receives `s × ss_income`. Each payment starts in the full
  calendar year `floor(birth year + ss_age)`, in today's dollars.
- s is `spouse_salary_share`. When s = 0, p1 receives everything.
- There is no spousal top-up and no death.
- In 11 specs s is drawn uniformly from [0, 0.5]. In BU-4 it is fixed at 0.

**Two ways to set the PIAs** (probe `probe_ss.py`, 96 records, both people ending in `planning_year`):

- **A. Each person's own PIA.** `PIA_i = round(record_i / 12 / f_i)`, with each person's own FRA factor.
  - The result is exact only when s ≥ s*. In that case the probe's married-specific gap is 0.0% in
    every record.
  - s* is the smallest p2 share for which Owl pays no top-up. It is
    `k / (1 + k)`, with `k = 0.5 fsp2 f2 / (f1 (fsp2 + max(0, f2 - 1)))`.
  - For claims before FRA with equal factors, s* is exactly 1/3. After FRA it is `0.5 / (f + 0.5)`, so
    0.287 at 70.
  - 67 of the 96 records have s < s*: BR-7 5, BU-4 8, IV-1 5, IV-2 3, IV-3 7, IV-5 5, IV-7 6, SR-1 6,
    SR-2 5, SR-3 7, SR-5 5, SR-7 5.
  - In those 67 records, Owl's top-up to p2 is $628 to $38,996 a year once both have claimed. The median
    is $14,122. As a share of the household's SS it is 1.1% to 49.8%, median 22.1%.
  - Over a lifetime, Owl pays a median 11.6% more SS than the record and at most 49.8% more. The worst
    case is BU-4, where s = 0 and p2 gets the whole spousal half.
- **B. Forced split.** Set `s_owl = max(s, s*)`, `PIA1 = round((1 - s_owl) SS / 12 / f1)` and
  `PIA2 = ceil(s_owl SS / 12 / f2)`.
  - Once both have claimed, the household total matches the record within 0.05% of SS a year in all 96
    records.
  - The married-specific lifetime gap is median -0.07% and worst -4.26%.
  - The whole gap falls in the years when p1 has claimed and p2 has not yet. There are up to 4 such
    years, one per year of age gap. In each, Owl pays `(s_owl - s) × SS` less than the record.
  - Median lifetime gap by age gap: +0.02% at gap 0, -0.40% at 1, -0.82% at 2, -1.65% at 3,
    -3.07% at 4. The largest single-year shortfall is $26,237 (BU-4_r2).
  - In the 67 forced records, p2's share rises by (s* - s). Under M1 nobody dies, so the split has no
    other effect.
- **Shared with single people.** Owl pays from the month after the snapped claim age, while the record
  pays the whole calendar year from `floor(birth + ss_age)`. That timing alone, with each person's own
  stream at the exact split, moves lifetime SS by -3.74% to +0.01% (median -1.27%). Snapping can also
  move the claim a year later: BR-7_r2 claims at 64.989, which snaps to 65.0, so payment starts a year
  after the record's.
- **Recommendation: use B.** It reproduces the household total, which is what taxes and the cash flow
  read in a plan with no death. The remaining gap is small, bounded, and falls in the gap years. A also
  misstates the household's income permanently, by up to half of its SS. Both are only fidelity to the
  record. The rule and Owl's yardstick both read the same Owl streams, so "rule-caused" judgments are
  unaffected either way.

## 7. Objective and bequest

- **maxBequest maximizes the household's after-tax estate at the end of the plan.** That is the sum over
  both people of their balances at index `N_n`, the end of the longer horizon, so the end of the last
  survivor. Pre-tax and HSA money is weighted (1 - nu) (`owl/plan.py:4827-4832`). The default nu is 0.30
  (`owl/plan.py:536`). The converter sets 30% (`broad/cases/convert.py:65`).
- **The reported bequest** is `plan.bequest`, the same final estate in today's dollars
  (`owl/plan.py:7811-7818`). The first-death partial bequest is reported separately as `partialBequest`
  (`owl/plan.py:7725-7750`). The two are summed only in the lifetime summary (`owl/plan.py:1146`).
- **`netSpending` sets `g_0`, the household's first-year spending after tax and Medicare premiums**
  (`owl/plan.py:3767-3769`, cash-flow row `3861-3918`). Each later year is fixed relative to it by
  `xiBar_n` (`owl/plan.py:3921-3928`). With a survivor phase the need becomes `chi × g_0` (real) from
  `n_d`. Without one it never changes.
- **Probe:** the solved IV-1_r3 plan has `g0 = $97,589.13`. That equals `expenses + health - 2 B0` as set.
  Its conversion schedule meets the $100k cap per person in 21 of the 32 years where conversions are
  allowed.

## 8. The adapter end to end

As far as I read it, `adapter/case.py` and `adapter/core.py` support two people end to end. The probe
built, solved and extracted a strategy for a two-person case with no change.

- **`case.py`.** It accepts one or two names, with one date of birth and one life expectancy per person
  (`adapter/case.py:180-188`). It checks timeseries against each person's own last year
  (`adapter/case.py:204-214`, `377-416`). `build` shifts both life expectancies by the same amount
  (`adapter/case.py:244-245`), so equal horizons stay equal.
- **Couple keys are accepted.** The case can set `spousal_surplus_deposit_fraction`,
  `beneficiary_fractions`, `surviving_spouse_spending_percent` and `social_security_survivor_claim_age`.
  These are schema keys (`owl/config/schema.py:88-90`, `119-132`, `260`), and the adapter refuses none of
  them (`adapter/case.py:62-87`).
- **Strategy and pins.** `strategy` records conversions and each account's withdrawals per person, keyed
  `roth_conversion:<name>` and `withdrawal:<account>:<name>` (`adapter/core.py:245-255`). The probe
  produced 10 keys for P1 and P2. `as_it_stands` holds every person at zero conversions
  (`adapter/core.py:257-263`). `pins` pins each person's conversions up to that person's own horizon,
  including the simulator's one committed year (`OWL_SIMULATOR_CARRY = Carry(COMMIT_AND_RECOURSE, 1)`,
  `adapter/__init__.py:151`), and skips a person excluded by `noRothConversions`
  (`adapter/core.py:268-316`).
- **Paths.** `simulate`, `_many` and `_on_path` deep-copy the template and replace only the rates
  (`adapter/core.py:342-416`). Nothing there is per person.
- **`net_to_heirs`** is `plan.bequest` (`adapter/core.py:236-241`, `387`). It leaves out
  `partialBequest`. That matters only when some `phi_j < 1`, and the default is 1.
- **One single-person assumption, in a report.** `OwlOptimizer.optimize` labels the yearly schedule with
  p1's age and sums conversions and withdrawals over both people (`adapter/__init__.py:99-108`).
  Neither the replay nor the yardstick uses it.
- **The replay side assumes one person throughout:**
  - `rules/replay_base.py:94` asserts `N_i == 1`.
  - It reads index 0 for alpha, n595, rho, zeta, the Medicare months, x, w, the opening balances, other
    income and yob (`rules/replay_base.py:140-185`; `med_frac` at `171`).
  - Its state retirement-exemption cap reads person 0 (`rules/replay_base.py:265`).
  - `rules/rules.py:96` and `110` read `b_ijn[0]` and `d_in[0]`.
  - `rules/cases.py:143-145` and `175-176` refuse married specs and two-name documents.
  - `rules/cases.py:256-259` reads `w_ijn[0]` and `x_in[0]` in the plan facts.
  - `broad/cases/convert.py:103-104` refuses married records.
  - `rules/truth_cell.py` holds nothing person-specific. It calls `core.simulate` and `core._many`.

## Implications for a per-spouse replay rule

**M1, recommended for the 12 married specs.** It matches the record's "no death, household totals":

- both people end in `planning_year` (`life_expectancy_i = planning_year - birth_year_i`, so p2's is
  95 minus the age gap);
- every account is held by p1, and p2 holds zeros;
- `spousal_surplus_deposit_fraction` is 0;
- the PIAs come from option B;
- `netSpending = expenses + health - 2 B0` and `other_medical = health - 2 B0`;
- the flat profile and xmax stay as for singles (xmax applies to p1).

Under M1 Owl's p2 rows are identically 0 (probe), so the replay stays a one-account-holder replay. These
changes are needed, none of them a rule change:

1. **Relax the single-person assertion** in `params_from_plan`. Accept `N_i == 2` only when all of these
   hold: `n_d == N_n`; `beta_ij[1] == 0`; `w_ijn[1]`, `x_in[1]` and `d_in[1]` are all 0 in the solved
   plan; and `eta == 0`. Refuse anything else.
2. **Add up the two Social Security streams.** Use `zeta = zeta_in.sum(axis=0)`. Owl's taxability and
   cash flow already use the household sum (`owl/plan.py:7511`, `3880-3891`).
3. **Add up the Medicare months.** Use `med_frac = months.sum(axis=0) / 12`. Owl charges each covered
   person the base premium plus the same household-tier surcharge (`owl/tax_federal.py:601-613`), so the
   replay's `medicare()` formula, multiplied by the summed fraction, is exactly `mediCosts`.
4. **Leave the rest as it is.** `taxParams`, `seniorBonusSchedule`, `filingStatusIndex_n` and
   `irmaaStatus` are already called with `p.N_i`, `p.n_d`, `p.i_d` and `p.horizons`
   (`rules/replay_base.py:102-104`, `134`, `173`). With `N_i = 2` they return the MFJ tables, a 65+ addition per
   spouse, a senior-bonus count of 0 to 2, and the joint IRMAA table every year.
   - `bonus_count × the per-person bonus` matches Owl, because each person's phase-out is the same
     function of household MAGI (`owl/tax_federal.py:1098-1100`).
   - `rho`, `n595`, `alpha`, `b0`, `x`, `w`, the state exemption cap and `b_ijn[0]` stay p1's.
     That is correct because p2 has no eligible income. Owl's state exemption is capped per person by the
     person's own pre-tax withdrawals and conversions (`owl/plan.py:3207-3217`), so p2's cap is unused
     in Owl as well.
5. **Keep V0's steps (1) to (8) unchanged.** There is one conversion stream, p1's. The income cap reads
   household ordinary income under MFJ brackets. The HSA cap is the household's. The top-up and
   deposits use p1's accounts.
6. **The rule needs no per-spouse refinement.** What changes is that the thresholds the income cap
   targets are the MFJ ones, and that the two Medicare premiums and the two Social Security streams
   start in different years.
   - One parameter question: whether `pretax_to_target` should aim at a different bracket edge for a
     couple. It reads Owl's own `O_plan`, so it follows the plan.

**M2: if a survivor phase is ever wanted** (horizons differ, or p2 holds accounts). A per-spouse replay
would then need all of the following:

1. **Accounts and shares per person.** Balances held per (person, account). Shares and caps per person:
   the plan's `fw[i]`, `fx[i]` and xmax per person, and no conversion in each person's last two years or
   after the death.
2. **The transfer.** At the end of year `n_d - 1`, the deceased's end-of-year balances move into the
   survivor's same accounts (phi = 1).
3. **From year `n_d`:**
   - spending need × chi;
   - single brackets, deductions and Social Security, NIIT and capital-gains thresholds;
   - the deceased's Medicare months stop;
   - the deceased's Social Security stops, and the survivor gets the larger of their own benefit and the
     survivor benefit (both are already in `zeta_in`);
   - the RMD uses the survivor's own rate on the merged pre-tax balance, and only when the survivor
     started with pre-tax money (Owl's quirk, `owl/plan.py:3085`).
4. **From `n_d + 2`:** the single IRMAA table.
5. **Deposits.** Split by eta while both are alive, then all to the survivor.
6. **Decision rules.** Which spouse's conversion the income cap cuts first, which spouse's account the
   top-up draws first, and in what order.

M2 also departs from the record, which models no death, so it is not needed for the benchmark.

## Gaps that remain under M1 (record against Owl, not rule against Owl)

- **Social Security under option B.** The household's SS is up to `(s* - s) × SS` a year short of the
  record in the up to 4 gap years. Lifetime, that is median -0.07% and worst -4.26% (section 6). On top of
  that comes the timing gap that single people share.
- **Medicare before 65.** In the years before each spouse turns 65, the need is one base premium
  ($2,434.80 today) below the record's for each spouse not yet 65. That is up to 2 B0 = $4,869.60 a year
  while both are under 65.
  - IV-1_r3: p1 reaches Medicare in 2029 and p2 in 2030. So 2026-2028 lack 2 B0 and 2029 lacks one B0.
    That is about 5% of the $97.6k need in 2026-2028 and 2.5% in 2029.
  - The fixes the single converter rejected stay rejected: ACA premiums and big-ticket items
    (Lambda_in at `rules/replay_base.py:96-97`, ACA at `137`).
- **IRMAA.** Surcharges follow Owl's tiers and are extra to the record's flat health figure, as for
  single people.
- **State tax.** Owl applies real state brackets, while the record uses a flat rate (`mcc/tax.py:81`).
  This is not specific to couples. IV-5 and SR-5 use CA, NY, NJ, OR and MN; the other married specs use
  states with no income tax.

## Not confirmed

- **No M1 replay has been run.** It is not known whether a replay of a married plan on Owl's mean path
  reproduces Owl's conversions and heirs as closely as it does for single people. The checks
  `mean_path.json` and `owl_pinned_hsa.json` would need a married run.
- **The yardstick on a couple.** I did not run Owl's per-path simulation on a couple. Settling, which
  takes the better of two solves, was not run either; only `core.solve` was. A first-year pin on
  p1 alone is assumed to behave as it does for single people.
- **Medicare months near a birthday.** `medicareMonths` was checked only at the converter's 15 January
  birthday. With that birthday, Medicare starts in January of the 65th year (probe: 2029 and 2030).
- **Owl's RMD quirk.** "No RMD row when the starting pre-tax balance is 0" is read from code
  (`owl/plan.py:3085`). It was not exercised, because no probe had a death.
- **Owl's own convergence and gaps on couples.** IV-1_r3 settled as "oscillatory" in 1.02 s.
  `adapter/core.py:20-21` mentions a 0.7% loop spread "on a couple's case". I did not measure it on the
  married records.

## Correction (design review, 2026-12-07)

Section 1 says Roth seasoning does not bind for p1 because p1 is at least 60. That holds only for the early-withdrawal rows (`owl/plan.py:3297-3330`, which stop at `min(n595, n_d, horizons)`, line 3322). The maturation rows (`owl/plan.py:3229-3295`) apply at every age (docstring 3243-3247; no age test in the loop at 3263): each year they keep the Roth balance at or above the last four years' conversions, grown at the account's returns. They bind for p1 under M1. See `married/design.md` A.3, B.5 (`roth_retainer_breach`) and G.1.10.
