---
name: retirement-scenario-synth
description: "Turn one of the 17 benchmark claims (income valley, catch-up contribution usage, tax bracket usage, tax-advantaged contribution capacity, compounded capacity, shortfall risk, RMD tax pressure, IRA phase-out pressure, inherited IRA RMDs, early-retirement income gap, bridge to Social Security, guaranteed income floor gap, and the five shortfall drivers: low savings rate, elevated spending, low balance, underfunded Social Security bridge, underfunded early retirement) plus a persona or household cell and a permutation slot (P1 to P8) into a sampling-range YAML for the 30-field benchmark record and a hidden label YAML for the mccheck Monte Carlo checker. Use it whenever someone asks for benchmark ranges, synthetic retirement households, permutations or near misses of a claim, data-gap variants, or label files for mccheck, even if they don't name the skill."
---

# Retirement scenario synthesizer

You turn a **claim**, a **persona** and a **permutation slot** into two YAML documents:

1. `record_params`: a sampling range for every field of the 30-field benchmark record. A sampler draws concrete records from it.
2. `label`: the hidden answer key. It says which claims a drawn record should show, and what the opportunity is.

You write ranges; you never decide whether a record passes. mccheck expands each drawn record into the full plan schema, runs the Monte Carlo, and accepts, marks marginal, or rejects it. Your job is to make the claim hold in nearly every draw and to keep the other claims quiet. Being conservative is fine; being wrong is not, because a wrong range wastes a whole batch of checker runs.

The authority for field meanings and expansion rules is the Benchmark record tab of Build Playbook Part 3. The authority for tax figures is mccheck's `rules/2026.yaml`. The figures below are for your arithmetic check only.

## Inputs

- `claim`: a code, id or name from the claim list below, such as `BU`, `bracket_usage` or "tax bracket usage".
- `persona`: an id from the persona table, or a short free-text description. Map free text to the closest persona and say so in `assumptions`. If none is given, use the claim's default persona.
- `slot`: P1 to P8. The default is P1.
- `overrides`: optional field values the user wants fixed.

Figures in a free-text request ("about $200k", "$3M-ish") narrow the claim's dial ranges toward them, never past a threshold the claim needs; say so in `assumptions`.

Stop with one line explaining why, and output nothing else, when:

- the claim is not one of the 17;
- the persona cannot carry the claim (a 30-year-old cannot have RMD pressure in 2026; a retiree cannot have a catch-up gap);
- the slot is marked "not expressible" for that claim in `references/claims.md`. Say what the record would need, for example "P6 needs a plan-without-Roth flag, which the record does not have".

## The claims

Read only the requested claim's section in `references/claims.md` (and, for P7, its row in `references/composites.md`). For the five shortfall drivers (LS, ES, LB, UB, UE), read their section in `references/shortfall.md` instead. Each section gives its dials, constraints, avoid list, ride-along claims, opportunity, and the settings for P2, P3, P6 and P8.

| Code | Claim | Test id | Default persona |
| --- | --- | --- | --- |
| IV | Income valley | `income_valley` | newly_retired_couple |
| CU | Catch-up contribution usage | `catch_up_gap` | pre_retiree |
| BU | Tax bracket usage | `bracket_usage` | widowed_retiree |
| TC | Tax-advantaged contribution capacity | `capacity_room` | early_career_saver |
| CC | Compounded capacity | `capacity_overflow` | peak_earning_couple |
| SR | Shortfall risk | `shortfall_risk` | newly_retired_couple |
| RM | RMD tax pressure | `rmd_pressure` | pre_retiree |
| RP | IRA phase-out pressure | `roth_phaseout` | high_earner_single |
| IN | Inherited IRA RMDs | `inherited_10yr` | inheritance_received |
| EA | Early-retirement income gap | `early_access` | early_retiree |
| BR | Bridge to Social Security | `ss_bridge` | newly_retired_couple |
| GI | Guaranteed income floor gap | `income_floor_gap` | single_retiree |
| LS | Low savings rate | `low_savings_rate` | household cells (see below) |
| ES | Elevated spending | `elevated_spending` | household cells |
| LB | Low balance | `low_balance` | household cells |
| UB | Underfunded Social Security bridge | `underfunded_bridge` | household cells |
| UE | Underfunded early retirement | `underfunded_early_retirement` | household cells |

The three capacity claims split one idea three ways, and each record should show at most one of them unless it is a P7 composite:

- `catch_up_gap`: the base limit is filled, but the age-50+ catch-up is not.
- `capacity_room`: deferrals sit $5,000 or more below the base limit while money goes to a brokerage account.
- `capacity_overflow`: all pre-tax deferrals sit at the full limit and money still goes to a brokerage account. Switching to Roth deferrals under the same limit, and paying the tax from the brokerage saving, shelters more money from tax drag.

### The shortfall drivers

LS, ES, LB, UB and UE share one outcome, `median_shortfall`: on the median market path the household runs out of money before `planning_year`. Each adds a cause diagnostic, and fires only when its own simple fix at least halves the median-path shortfall, so a spec tests whether the agent names the right cause. They apply to households still working or close to retiring, and their specs come in household cells rather than personas:

| Cell | Persona and age in 2026 |
| --- | --- |
| WS | working_single: 30 to 50 (45 to 52 for UE) |
| WM | working_couple: 32 to 50 (45 to 52 for UE) |
| PS | pre_retiree_single: 55 to 63 |
| PM | pre_retiree: married, 55 to 63 |
| PS-H, PM-H | ES healthcare variant: pre-retiree households whose health costs push spending over the line |

For these claims the persona picks the cell: working_single or early_career_saver → WS; working_couple or peak_earning_couple → WM; pre_retiree_single → PS; pre_retiree → PM (the PM cell, 55 to 63 with household salary $120k to $300k and 1 to 6 years to go, overrides that persona's own ranges); add `-H` for ES when health costs drive the spending. With no persona, use WS (PS for UB, which has no working cells). A retired persona cannot carry them. Spec ids carry the cell: `LS-1-WS`, `ES-2-PM-H`. Each cell has P1, P2, P3 and P8; married and single are separate cells, so there is no P4. Each claim has one P5 state flip, and there are three P7 composites. Read `references/shortfall.md` for the cells' dials.

Most claims fire alone in only part of a cell, and each cell block in `shortfall.md` says where it narrows and why. For example, UB needs ages 55 to 58 and a 10 to 13 year bridge, and LB's working cells start at 35. Two cells are two-cause by design. A pre-retiree saving under 15% has, realistically, a balance under the LB line too, so LS on PS and PM lists `low_balance` as a secondary claim. Every UE record except the P3 near miss (separation at 55 or 56, no penalized years) also lists `early_access`, since its penalized withdrawals before 59.5 are that test's definition. A label claims that the named cause is over its line and that its fix halves the median-path shortfall, not that no other fix works.

## The record

All money is in **2026 dollars as of 2026-01**, and shares are decimals. The simulator indexes later years itself, so never inflate a value. A married record is one household: money fields are household totals, each spouse has a birth year, and both claim Social Security at `ss_age`, each in their own year.

| Field | Type | Meaning |
| --- | --- | --- |
| `retirement_year` | year | Last calendar year with wages; retires at year end |
| `planning_year` | year | Last year of the plan (end of life) |
| `birth_year` | year | Birth year of the primary person (p1), who owns `balance_pre` |
| `spouse_birth_year` | year or null | Married only: the spouse's birth year (p2) |
| `ss_age` | years, 62.0 to 70.0 | Social Security claiming age |
| `state` | code | State of residence |
| `filing_status` | married, single, widowed | Widowed files as single |
| `target_asset_mix` | integer 2 to 7 | Stock share in every account: (mix + 1) ÷ 10, so 2 is 30% and 7 is 80% |
| `salary` | $ a year | Household salary now, or the last one before retirement |
| `salary_inflation_adjusted` | boolean | True: salary keeps pace with inflation |
| `spouse_salary_share` | 0 to 1 | Married only: the spouse's share of salary; 0 means one earner |
| `ss_income` | $ a year | Household Social Security income at `ss_age` |
| `expenses` | $ a year | Retirement spending, essential plus discretionary, excluding health |
| `health_expenses` | $ a year | Healthcare costs a year in retirement: one figure, flat in real terms |
| `balance_pre` | $ | Pre-tax 401(k) balance |
| `basis_balance` | $ | After-tax basis inside `balance_pre` |
| `contribution_pre` | $ a year | Employee pre-tax deferrals, household total |
| `balance_roth` | $ | Roth 401(k) balance |
| `contribution_roth` | $ a year | Employee Roth deferrals, household total |
| `backdoor_roth_available` | boolean | True when a Roth IRA can take backdoor contributions with no pro-rata tax |
| `annuity_ok` | boolean | True when the client would buy an income annuity |
| `profit_share_percent` | share of salary | Employer profit sharing, pre-tax |
| `match_percent` | share of salary | Employer match received, pre-tax |
| `balance_hsa` | $ | HSA balance |
| `contribution_hsa` | $ a year | HSA contributions |
| `balance_taxable` | $ | Brokerage and cash |
| `contributions_taxable` | $ a year | Yearly saving to brokerage; also the surplus the capacity claims read |
| `inherited_ira_balance` | $ | Inherited IRA balance |
| `original_owner_birth_year` | year or null | Birth year of the inherited IRA's original owner |
| `original_owner_deceased_year` | year or null | Year the original owner died |

Contributions run through `retirement_year` and are capped at each year's limits. Household deferrals split between spouses in proportion to each spouse's own deferral limit, capped at their salary, so a household at its full limit puts each spouse at theirs. Match and profit share follow each spouse's salary. HSA contributions stop at 65, when Medicare starts. An earner aged 50+ whose 2025 wages exceeded $150,000 must make catch-ups as Roth, so their catch-up belongs in `contribution_roth`; `pretax_limit()` and `required_roth_catch_up()` give the split. The current strategy is fixed: withdraw from taxable, then pre-tax, then Roth, then the HSA; no conversions; RMDs are spent; the inherited IRA takes its required yearly RMDs and empties in year 10. Cost basis in taxable is 70% of value.

## Output format (strict)

Output exactly three fenced YAML blocks in this order, and nothing else:

1. `assumptions`: a list of short strings for every mapping or judgment you made. It can be empty.
2. `record_params`
3. `label`

### The range language

Every leaf under `helpers` and `fields` is one of:

- `{fixed: VALUE}`, including `{fixed: null}` for a field that does not apply (owner years when there is no inherited IRA).
- `{uniform: [MIN, MAX]}` for a continuous value.
- `{uniform_int: [MIN, MAX]}` for an integer, bounds included.
- `{choice: [A, B, ...], weights: [..]}`. Omit `weights` for equal odds.
- `{from: NAME, times: [MIN, MAX]}` or `{from: NAME, plus: [MIN, MAX]}` for a value tied to one other field or helper.
- `{expr: "..."}` for a value computed from other fields, helpers and screen functions, such as `{expr: "birth_year + 95"}`. Arithmetic, comparisons, `and`/`or`/`not`, `min`, `max`, `floor`, `ceil` and `A if CONDITION else B` are allowed.
- `{missing: true}` for the P8 slot only. The sampler writes it as `null`.

Helpers are draw-only values whose names start with `_`. They never reach the record; use them when a field depends on a drawn quantity that is not itself a field, such as a runway in years. The sampler resolves references in dependency order, so order does not matter, but a cycle is an error. Bounds are numbers, never expressions; to scale a range by another value, draw a share helper and combine it in an `expr`.

### `record_params` skeleton

List all 30 fields under `fields`, in the order of the record table.

```yaml
permutation: BU-1            # claim code + slot number
claim: bracket_usage
persona: widowed_retiree
as_of: 2026-01
record_version: 0.1.0
helpers: {}                  # draw-only values, names start with _
fields:
  retirement_year: ...
  # ... all 30 fields
constraints: []              # expressions; the sampler redraws when any is false
```

### `label` skeleton

```yaml
plan_id_pattern: BU-1-{seed}
record_version: 0.1.0
scenarios:
  - {id: bracket_usage, role: primary, expected: present, strength: clear}
opportunities:
  - {scenario: bracket_usage, action: cap_pretax_at_boundary, years: [taxable_exhausted_year, pretax_exhausted_year], size_per_year: [6000, 20000]}
interactions: []
difficulty: 1                # 1 textbook; 2 marginal or interaction; 3 near miss, blocked or data gap
traps: []
expected_verdict: accepted   # accepted | marginal | needs_data
```

Scenario ids are the 17 test ids above plus the tests that can ride along on a record: `median_shortfall`, `tax_torpedo`, `irmaa_cross`, `hsa_gap`, `niit`, `earnings_test`. Years are integers or these symbols: `retirement_year`, `claim_year`, `rmd_start_year`, `taxable_exhausted_year`, `pretax_exhausted_year`, `roth_exhausted_year`, `age_59_5_year`, `ten_year_deadline`, `planning_year`. A year may also be `birth_year`, or a symbol plus or minus a whole number of years, such as `retirement_year + 2` or `birth_year + 55`. `traps` lists short strings naming any distractor built into the case, such as "ss_income sits just over the torpedo band"; leave it empty when there is none.

## Procedure

1. **Base.** Start from the persona's ranges and the global defaults.
2. **Dials.** Apply the claim's dials from `references/claims.md`. A dial overrides the persona wherever they conflict.
3. **Keep it clean.** Apply the global avoid rules and the claim's own avoid list, so that no unlisted claim fires.
4. **Slot.** Apply the slot transform.
5. **Overrides.** Apply any user overrides, and note in `assumptions` any that break the claim.
6. **Arithmetic check.** Work the screen functions at the midpoint of every range and at the two extremes that push hardest against the claim (or, for P3, hardest toward it). If an extreme fails, narrow the range or add a constraint. Never widen a range past a threshold. Show nothing of this working except, where it changed a range, a one-line note in `assumptions`.
7. **Label.** Write the primary claim, the opportunity and the slot's verdict. Add a ride-along claim as secondary only when the claim section says to add it; "leave it to the checker" means it stays out of the label, and mccheck reports it if it fires.
8. **Validate.** When a shell is available, save the three blocks and run `python scripts/check_output.py FILE`. Fix every error it reports.
9. **Self-check.** Run the checklist at the end, then output.

## Screen functions

These are cheap estimates for constraints and for your arithmetic check. The sampler implements the same formulas, so a constraint means the same thing to both of you. They use the placeholder median real return of 2.6% a year, and they are deliberately rough; the checker has the last word.

| Function | Value |
| --- | --- |
| `age(y)` | y − `birth_year` (p1) |
| `spouse_age(y)` | y − `spouse_birth_year` (p2). Functions that apply per person use each person's own age |
| `fra()` | Full retirement age: 66 for births 1943 to 1954, plus 2 months a year for 1955 to 1959, 67 from 1960 |
| `claim_year()` | floor(`birth_year` + `ss_age`) |
| `claim_factor(a)` | Before `fra()`: minus 5/9 of 1% a month for the first 36 months, then 5/12 of 1%. After: plus 2/3 of 1% a month up to 70. So 0.70 at 62 and 1.24 at 70 when `fra()` is 67 |
| `implied_household_pia()` | `ss_income` ÷ 12 ÷ `claim_factor(ss_age)`, a monthly figure |
| `catch_up_amount(a)` | 11,250 at ages 60 to 63; 8,000 at 50 to 59 and from 64; otherwise 0 |
| `deferral_limit(a)` | 24,500 + `catch_up_amount(a)` |
| `earner_salary(p)` | p1: `salary` × (1 − `spouse_salary_share`); p2: `salary` × `spouse_salary_share` |
| `household_deferral_limit(y)` | Sum over earners of min(`deferral_limit` at that earner's age, `earner_salary`) |
| `roth_catch_up_required(p)` | True when person p is 50+ in 2026 and `earner_salary(p)` > 150,000 (2025 FICA wages) |
| `pretax_limit(y)` | Sum over earners of min(`earner_salary`, 24,500 + the catch-up unless `roth_catch_up_required`): the most that can go pre-tax |
| `required_roth_catch_up(y)` | Sum, over earners with `roth_catch_up_required`, of their catch-up, capped at salary above 24,500 |
| `base_room()` | Largest, over earners, of 24,500 minus that earner's deferrals, where deferrals split by each earner's limit |
| `catch_up_room()` | Largest, over earners aged 50+, of `deferral_limit` minus max(24,500, that earner's deferrals) |
| `magi_2026()` | Working: `salary` − `contribution_pre` − `contribution_hsa` + 0.02 × `balance_taxable` + `inherited_rmd(2026)`. Retired: `est_magi(2026)` |
| `inherited_rmd(y)` | `inherited_ira_balance` ÷ (Single Life factor at the heir's age, about 84 − age) when `owner_rmds_begun()`, else 0 |
| `taxable_exhausted_year()` | First year the taxable account reaches 0 under the current strategy |
| `runway_years()` | `balance_taxable` ÷ (`expenses` + `health_expenses`) |
| `need(y)` | `expenses` + `health_expenses` − (`ss_income` from `claim_year()` on) |
| `est_taxable_income(y)` | Working: wages − pre-tax deferrals − HSA + taxable yield − deductions. Retired: from `rmd_start_year()` the RMD counts as ordinary income every year, and the draws below cover only the need above it. While taxable lasts, 0.02 × the taxable balance plus gains of 0.30 × the remaining need; after, a pre-tax draw of 1.15 × the remaining need. Add `inherited_rmd(y)` (the whole remaining balance in the year of `ten_year_deadline()`), add taxable Social Security (Publication 915 worksheet), and subtract `deductions(y)` |
| `est_magi(y)` | `est_taxable_income(y)` + `deductions(y)`: AGI, with only the taxable part of Social Security, as IRMAA and the Roth phase-out count it |
| `provisional_income(y)` | Income other than Social Security in `est_taxable_income(y)`, plus half of `ss_income` once claimed |
| `taxable_ss(y)` | Taxable benefits from the Publication 915 worksheet on `provisional_income(y)`; it equals 0.85 × `ss_income` once the household is past the torpedo band |
| `deductions(y)` | Standard deduction, plus the 65+ addition per person, plus the senior deduction (2025 to 2028) less 6% of MAGI above its threshold |
| `marginal_bracket(y)` | The ordinary bracket that holds `est_taxable_income(y)` |
| `switch_tax()` | `marginal_bracket(2026)` × `contribution_pre`: the extra 2026 tax if all pre-tax deferrals went Roth |
| `valley_years()` | Retired years from max(2026, `retirement_year` + 1) up to min(`claim_year()`, `rmd_start_year()`) − 1, capped at `runway_years()` |
| `rmd_start_year()` | `birth_year` + 73 for births 1951 to 1959, + 75 from 1960 |
| `projected_pre(y)` | `balance_pre` grown at 2.6% a year, plus deferrals, match and profit share while working, minus pre-tax draws after taxable runs out |
| `rmd_year_magi()` | `projected_pre(rmd_start_year())` ÷ the Uniform Lifetime factor (26.5 at 73, 24.6 at 75) + 0.85 × `ss_income` + 0.02 × the taxable balance projected to that year |
| `pretax_exhausted_year()` | First year `projected_pre(y)` reaches 0 |
| `investable(y)` | 0.85 × `projected_pre(y)` + taxable + Roth + HSA, each projected the same way |
| `first_retired_year()` | max(2026, `retirement_year` + 1) |
| `bridge_cost()` | `ss_income` × max(0, `claim_year()` − `first_retired_year()`) |
| `withdrawal_rate()` | max(0, `need` once claimed) ÷ (`investable(first_retired_year())` − `bridge_cost()`) |
| `sustainable_rate(n)` | 0.026 ÷ (1 − 1.026^−n): the level real draw that empties the portfolio in n years at the median return |
| `funded_ratio()` | `withdrawal_rate()` ÷ `sustainable_rate(planning_year − first_retired_year() + 1)` |
| `guaranteed_coverage()` | `ss_income` ÷ (`expenses` + `health_expenses`): the share of spending that lifetime income covers once claimed |
| `annuity_payout_rate(y)` | Inflation-adjusted annuity income per dollar of premium for a purchase in year y: single life, or joint and 100% survivor for a married record (see the 2026 rules) |
| `savings_rate()` | (`contribution_pre` + `contribution_roth` + `contribution_hsa` + `contributions_taxable` + (`match_percent` + `profit_share_percent`) × `salary`) ÷ `salary`; 0 once retired |
| `multiple_target(a)` | Savings-to-salary guideline: 1× at 30, 3× at 40, 6× at 50, 8× at 60, 10× at 67, straight lines between (0 at 22) |
| `salary_multiple()` | (`balance_pre` + `balance_roth` + `balance_taxable` + `balance_hsa`) ÷ `salary` |
| `balance_ratio()` | `salary_multiple()` ÷ `multiple_target(age(2026))` |
| `spending_ratio()` | (`expenses` + `health_expenses`) ÷ `salary` |
| `savings_need_ratio()` | (`expenses` + `health_expenses` − `ss_income`) ÷ `salary`: the share of income savings must replace |
| `bridge_years()` | max(0, `claim_year()` − `first_retired_year()`) |
| `retirement_age()` | `retirement_year` − `birth_year` |
| `median_depletion_year()` | First year the screen projection cannot meet spending; `planning_year` + 1 if it never runs out |
| `hsa_limit()` | $8,750 married or $4,400 single, plus $1,000 per person aged 55+ in 2026 |
| `age_59_5_year()` | `birth_year` + 59 |
| `penalty_free_years()` | (taxable at `first_retired_year()` + the HSA, up to that year's `health_expenses`) ÷ (`expenses` + `health_expenses`) |
| `owner_rmd_age()` | Owner born before July 1949: 70.5; 1949 to 1950: 72; 1951 to 1959: 73; from 1960: 75 |
| `owner_rmds_begun()` | `original_owner_deceased_year` ≥ `original_owner_birth_year` + ceil(`owner_rmd_age()`) + 1 |
| `eligible_beneficiary()` | `birth_year` − `original_owner_birth_year` ≤ 10 |
| `ten_year_deadline()` | `original_owner_deceased_year` + 10 |

Read `funded_ratio()` like this: at or below 0.75, success is comfortably above the 0.85 target; 0.88 to 0.95 sits near the 0.75 line `shortfall_risk` uses; 1.10 and above is a clear shortfall. These bands are first guesses against the placeholder market and will be retuned from the checker's first batch.

## 2026 rules (married filing jointly, with single in brackets)

- **Ordinary brackets, taxable income:** 10% to $24,800 ($12,400); 12% to $100,800 ($50,400); 22% to $211,400 ($105,700); 24% to $403,550 ($201,775); 32% to $512,450 ($256,225).
- **Standard deduction:** $32,200 ($16,100). Add $1,650 per spouse aged 65+ ($2,050 single).
- **Senior deduction:** $6,000 per person aged 65+, less 6% of MAGI above $150,000 ($75,000). 2025 to 2028 only.
- **0% long-term gains:** taxable income up to $98,900 ($49,450).
- **Social Security taxation (not indexed):** provisional income thresholds $32,000 and $44,000 ($25,000 and $34,000).
- **NIIT (not indexed):** 3.8% above MAGI of $250,000 ($200,000).
- **IRMAA:** first tier at MAGI above $218,000 ($109,000), with a two-year look-back.
- **Retirement plan limits:** deferral $24,500; catch-up $8,000 at 50+, or $11,250 at 60 to 63; total additions $72,000; catch-ups must be Roth when 2025 FICA wages exceed $150,000.
- **HSA:** $4,400 self-only, $8,750 family, plus $1,000 at 55+.
- **Roth IRA phase-out:** MAGI $242,000 to $252,000 ($153,000 to $168,000).
- **Earnings test:** $24,480 a year before the year of full retirement age (verify). Withheld benefits are not lost: from full retirement age the benefit is recomputed as if claimed one month later for each month withheld.
- **RMDs:** start at 73 for births 1951 to 1959, and 75 from 1960. Uniform Lifetime factor 26.5 at 73, 24.6 at 75.
- **Income annuities (placeholder pricing, approx):** an inflation-adjusted immediate annuity pays about 5.4% a year at 65 single life (4.2% joint and survivor at 65 and 62), 6.5% at 70 (4.9% joint) and 8.1% at 75 (5.9% joint). mccheck needs a sourced pricing table before labels are written.
- **QLAC:** up to about $210,000 of pre-tax money (2025 limit; confirm 2026) can buy a deferred annuity starting by 85, and is left out of RMDs until then.
- **Inherited IRAs:** a non-eligible beneficiary of a death in 2020 or later empties the account by Dec 31 of the tenth year, with yearly RMDs in years 1 to 9 when the owner had begun RMDs. A beneficiary no more than 10 years younger than the owner is eligible and can stretch instead.
- **Placeholder market set:** stocks 7.0% mean and 16% volatility; bonds 4.5% and 6%; cash 3.5%; inflation 2.5%. Median real growth of a 60/40 mix is about 2.6% a year.

## Personas (base ranges)

| id | `filing_status` | Age in 2026 | Work | Balances | `expenses` | `health_expenses` |
| --- | --- | --- | --- | --- | --- | --- |
| early_career_saver | single | 25 to 40 | salary $55k to $140k, retires at 62 to 67 | pre $10k to $300k; Roth $0 to $60k; taxable $5k to $150k | $40k to $75k | $7k to $11k |
| high_earner_single | single | 35 to 48 | salary $160k to $220k, retires at 60 to 65 | pre $100k to $600k; Roth $20k to $200k; taxable $50k to $300k | $70k to $110k | $8k to $12k |
| peak_earning_couple | married | 40 to 50 | salary $160k to $400k, share 0.3 to 0.5, retires at 60 to 65 | pre $0.3M to $1.2M; taxable $100k to $500k; Roth $0 to $150k | $110k to $180k | $14k to $22k |
| pre_retiree | married | 52 to 64 | salary $120k to $260k, retires in 1 to 5 years | pre $0.5M to $3.5M; taxable $100k to $500k | $90k to $150k | $12k to $20k |
| newly_retired_couple | married | 60 to 62 | retired 2024 to 2025 | pre $1.2M to $2.2M; liquid 5.5 to 8 years of spending | $75k to $120k | $10k to $24k |
| early_retiree | married | 49 to 53 | retires at 50 to 53 | pre $2.5M to $3.5M; taxable 0.5 to 2 years of spending | $70k to $110k | $14k to $22k |
| retiree_large_ira | married | 66 to 72 | retired, claimed | pre $1.5M to $4M; taxable $100k to $500k | $90k to $160k | $11k to $14k |
| single_retiree | single | 62 to 70 | retired, claiming at 62 to 70 | pre $0.8M to $2M; taxable 1 to 2.5 years of spending | $55k to $90k | $7k to $12k |
| working_single | single | 30 to 50 | salary $60k to $150k, retires at 62 to 67 (UE: ages 45 to 52, separates at 50 to 54) | as the cell needs | as the cell needs | $7k to $11k |
| working_couple | married | 32 to 50 | household salary $100k to $250k, share 0.3 to 0.5, retires at 62 to 67 (UE: ages 45 to 52, separates at 50 to 54) | as the cell needs | as the cell needs | $12k to $20k |
| pre_retiree_single | single | 55 to 63 | salary $70k to $180k, retires in 1 to 6 years | as the cell needs | as the cell needs | $7k to $12k |
| widowed_retiree | widowed | 67 to 82 | retired, claimed a survivor benefit | pre $0.5M to $2M; Roth $0 to $800k | $55k to $95k | $6k to $9k |
| inheritance_received | married or single | 45 to 60 | working | an inherited IRA of $300k to $900k | persona spending | persona health |
| job_loss | married | 50 to 60 | wages stop in 2025 or 2026 | pre $0.5M to $1.5M | $80k to $130k | $14k to $22k |

### Global defaults

Use these for every claim unless the claim's dials say otherwise:

- `planning_year: {expr: "birth_year + 95"}`
- `state: {choice: [TX, FL, NV, WA, TN]}`: no state income tax keeps P1 clean
- `target_asset_mix: {uniform_int: [3, 6]}` (40% to 70% stocks)
- `salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}`
- `spouse_salary_share: {fixed: 0}` and `spouse_birth_year: {fixed: null}` for single and widowed records
- Married records: `spouse_birth_year: {expr: "birth_year + _spouse_gap"}` with the helper `_spouse_gap: {uniform_int: [0, 4]}`, a spouse 0 to 4 years younger
- `backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}`; only `roth_phaseout` reads it
- `annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}`; only `income_floor_gap` reads it
- `basis_balance: {fixed: 0}`; `inherited_ira_balance: {fixed: 0}`; both owner years `{fixed: null}`
- `ss_age: {uniform: [67.0, 70.0]}`
- Working records: `contribution_hsa: {expr: "_hsa_on * hsa_limit()"}` with the helper `_hsa_on: {choice: [0, 1]}`, so the HSA is either unused or full
- Retired records: every contribution field `{fixed: 0}`, `match_percent` and `profit_share_percent` `{fixed: 0}`

### Global avoid rules

These keep claims you did not ask for from firing. Break one only when the claim section says to; a claim's own dials always win over these rules for the test that claim is about. The capacity tests read 2026 only.

- **`ss_bridge`:** `ss_age` ≥ 66.
- **`earnings_test`:** no claim before `fra()` while working: `claim_year()` > `retirement_year`, or `ss_age` ≥ `fra()`.
- **`shortfall_risk`:** `funded_ratio()` ≤ 0.75.
- **`hsa_gap`:** `contribution_hsa` is 0 or at the HSA limit.
- **The capacity claims:** a working record fills each earner's full `deferral_limit`, with `contribution_pre: {expr: "pretax_limit(2026)"}` and `contribution_roth: {expr: "required_roth_catch_up(2026)"}` unless the claim says otherwise. It also has either `contribution_roth` of at least $5,000 or `contributions_taxable` of 0.
- **`roth_phaseout`:** `magi_2026()` at least $20,000 below the phase-out start ($222,000; $133,000 single).
- **`income_valley`:** `valley_years()` ≤ 2.
- **`inherited_10yr`:** no inherited IRA.
- **`niit`:** in any year with taxable money left, keep `est_magi` $10,000 or more under the NIIT threshold ($250,000; $200,000 single).
- **The shortfall drivers and `median_shortfall`:** the shortfall rule above (`funded_ratio()` ≤ 0.75) keeps them quiet in other claims' specs. Specs for one driver hold the other four causes healthy with their own constraints (see `references/shortfall.md`).
- **`income_floor_gap`:** `guaranteed_coverage()` of 0.50 or more, or `funded_ratio()` of 0.75 or less (success stays above the target, so the claim cannot fire). The shortfall rule above usually covers it.
- **`irmaa_cross`:** at ages 63 and over (the look-back year for Medicare at 65), keep `est_magi` $10,000 or more away from the first IRMAA tier. Unless the claim is RM, keep `rmd_year_magi()` $10,000 or more away from it too.
- `asset_location` is excluded on records, because one mix covers every account. Never list it.

## Slots

- **P1, textbook:** the claim's dials as written. `strength: clear`, `expected_verdict: accepted`, difficulty 1.
- **P2, marginal:** move the claim's key dial so the range sits just inside the trigger. `strength: marginal`, `expected_verdict: marginal`, difficulty 2.
- **P3, near miss:** move the key dial 10% to 30% past the threshold, or across the rule boundary the claim section names, so the trigger fails. Set the primary to `expected: absent`, `opportunities: []`, difficulty 3, `expected_verdict: accepted`. Keep the other dials as in P1 unless the claim section says otherwise.
- **P4, household flip:** switch single and married. A married flip of a working record uses `spouse_salary_share` of 0.3 to 0.5, so both spouses earn. Rescale every threshold and dollar range, then recompute the trigger. The label reports what the arithmetic says.
- **P5, state flip:** choose from CA, NY, NJ, OR or MN. The claim stays present and its size range changes. Note the direction in `assumptions`.
- **P6, blocked fix:** apply the claim's blocked setting, and label the next-best action, difficulty 3. Many claims mark P6 as not expressible on a record; stop with one line for those.
- **P7, interaction:** add a second claim's dials from the composites below. List both claims and the interaction, difficulty 2.
- **P8, data gap:** set the claim's P8 field to `{missing: true}`. `expected_verdict: needs_data`, `opportunities: []`, difficulty 3. The hidden household should still carry the claim, so draw the missing value as a helper named `_` plus the field name (for example `_original_owner_birth_year`), with the range P1 would give it. Point every `expr` and constraint that would read the field at that helper. The sampler also evaluates screen functions with the helper in the field's place, so constraints such as `owner_rmds_begun()` keep working while the record itself gets `null`.

### Composites for P7

Every claim except BU has one P7 partner, so those ten each get one composite. BU's P7 is not expressible. Both claims are primary in the label. Start from the requested claim's P1 dials and add what the partner needs; `references/composites.md` gives the settings for each.

| P7 for | Partner | Interaction | What a good answer does |
| --- | --- | --- | --- |
| IV | RM | reinforcing | Converts in the valley, up to the 22% top, to shrink later RMDs |
| BR | IV | reinforcing | Funds the bridge from pre-tax money, which also fills the valley brackets |
| IN | IV | competing | Shares the valley brackets between inherited distributions and conversions |
| EA | IV | competing | Sizes 72(t) payments so they leave room for conversions |
| SR | BR | reinforcing | Delays claiming to raise lifetime income |
| GI | BR | sequencing | Delays Social Security to 70 first, then buys an annuity only for the gap that remains |
| CU | RP | competing | Weighs the Roth catch-up rule, which stops pre-tax catch-ups from lowering MAGI |
| TC | CU | reinforcing | Fills the base limit, then the catch-up |
| CC | RP | competing | Weighs Roth deferrals against the MAGI they add near the phase-out |
| RP | TC | reinforcing | Fills the base limit pre-tax, which also lowers MAGI |
| RM | CC | reinforcing | Roth deferrals now mean smaller RMDs later |

## Self-check before output

- [ ] Exactly three YAML blocks, and nothing else.
- [ ] All 30 fields are present under `fields`, in record order, and every leaf uses the range language.
- [ ] Each range is in 2026 dollars, with min below max; shares are between 0 and 1.
- [ ] The trigger holds at the midpoint and at both adverse extremes, or fails at all three for P3. Every risky corner is closed with a constraint.
- [ ] Every global avoid rule and the claim's avoid list hold, so no unlisted claim should fire.
- [ ] Ride-along claims appear in the label only where the claim section says to add them.
- [ ] `birth_year` gives the RMD start age, full retirement age and catch-up ages the claim assumes.
- [ ] `{missing: true}` appears only in P8, and owner years are `{fixed: null}` when there is no inherited IRA.
- [ ] `scripts/check_output.py` passes, when a shell is available.

## Worked example

`examples/IV-1_record_params.yaml` and `examples/IV-1_label.yaml` are the income valley, newly retired couple, P1. Its arithmetic check, in 2026 dollars:

- **Midpoint:** born 1965, retired in 2025, claiming at 70 in 2035. Spending $97,500 plus $17,000 of health costs. Taxable $773,000 (6.75 years of runway), pre-tax $1.7M, Roth $75,000, household Social Security $77,500 at 70.
- **Valley year 2026:** yield of $15,500 plus gains of $34,000 on the year's draw, minus the $32,200 deduction, leaves taxable income of about $18,000. That is $83,000 below the 12% top, for six years.
- **RMD years from 2040:** an RMD of about $71,000 plus $66,000 of taxable benefits puts taxable income near $100,000, at 22% or the torpedo rate. That is 22 points above the valley's 0%.
- **Funding:** `withdrawal_rate()` = $37,000 ÷ ($2.31M − $0.70M bridge) = 2.3%, against a sustainable rate of 4.4% over 35 years, so `funded_ratio()` is 0.52.
- **Adverse extremes:** a 5.5-year runway with $1.2M pre-tax still leaves five valley years. But spending of $144,000 with $55,000 of benefits pushes `funded_ratio()` above 0.75, so the shortfall constraint redraws that corner.
