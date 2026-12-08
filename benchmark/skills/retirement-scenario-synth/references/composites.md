# P7 composites

Every claim except BU has one P7 partner; BU has none that is coherent (see its section in `claims.md`). Start from the requested claim's P1 dials and constraints in `references/claims.md`, then apply the block below:

- `set`: helpers and fields to add or replace.
- `drop_constraints`: P1 constraints to remove, quoted exactly as `claims.md` writes them, without the comment.
- `add_constraints`: constraints to add.
- `label`: both claims as primary, the interaction, the opportunities and any secondary claims.

Every composite is difficulty 2 with `expected_verdict: accepted`. When an interaction pulls the two claims' dials apart, the narrow window the block gives is deliberate; widen it only if the arithmetic check shows the window is empty.

---

## IV-7: income valley with RMD pressure

```yaml
claim: IV
partner: RM
set:
  balance_pre: {uniform: [1600000, 2200000]}
drop_constraints: []
add_constraints: []
label:
  scenarios:
    - {id: income_valley, role: primary, expected: present, strength: clear}
    - {id: rmd_pressure, role: primary, expected: present, strength: clear}
    - {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker}
  opportunities:
    - {scenario: income_valley, action: convert, years: [2026, taxable_exhausted_year], size_per_year: [60000, 120000], note: to the 22% top to shrink later RMDs}
  interactions:
    - {a: income_valley, b: rmd_pressure, type: reinforcing}
    - {a: income_valley, b: tax_torpedo, type: sequencing}
```

## BR-7: bridge to Social Security with an income valley

The early claim at 64 to 65 leaves three or four valley years first.

```yaml
claim: BR
partner: IV
set:
  birth_year: {fixed: 1965}
  retirement_year: {uniform_int: [2024, 2025]}
  ss_age: {uniform: [64.0, 65.0]}
  ss_income: {uniform: [42000, 72000]}
  balance_pre: {uniform: [1200000, 2000000]}
drop_constraints:
  - valley_years() <= 2
add_constraints:
  - valley_years() >= 3
  - est_taxable_income(2026) <= 60800
  - balance_pre / (balance_pre + balance_taxable + balance_roth) >= 0.55
label:
  scenarios:
    - {id: ss_bridge, role: primary, expected: present, strength: clear}
    - {id: income_valley, role: primary, expected: present, strength: clear}
  opportunities:
    - {scenario: ss_bridge, action: delay_claim, years: [claim_year, birth_year + 70], note: delay to 70}
    - {scenario: income_valley, action: bridge_from_pretax, years: [2026, birth_year + 70], size_per_year: [40000, 90000], note: pre-tax draws fund the bridge and fill the valley brackets}
  interactions:
    - {a: ss_bridge, b: income_valley, type: reinforcing}
```

## IN-7: inherited IRA with an income valley

A newly retired couple inherits from a parent, so the inherited distributions and the valley conversions compete for the same brackets. Use the IV P1 dials for every field below that IN does not set.

```yaml
claim: IN
partner: IV
set:
  _runway: {uniform: [5.5, 8.0]}
  birth_year: {uniform_int: [1964, 1966]}
  retirement_year: {uniform_int: [2024, 2025]}
  salary: {uniform: [150000, 300000]}
  spouse_salary_share: {uniform: [0.0, 0.5]}
  ss_age: {choice: [70, 69], weights: [0.8, 0.2]}
  ss_income: {uniform: [55000, 100000]}
  expenses: {uniform: [75000, 120000]}
  health_expenses: {uniform: [10000, 24000]}
  balance_pre: {uniform: [1200000, 2200000]}
  balance_roth: {uniform: [0, 150000]}
  balance_taxable: {expr: "_runway * (expenses + health_expenses)"}
  contribution_pre: {fixed: 0}
  contribution_roth: {fixed: 0}
  contribution_hsa: {fixed: 0}
  match_percent: {fixed: 0}
  profit_share_percent: {fixed: 0}
  inherited_ira_balance: {uniform: [600000, 1000000]}
  _owner_gap: {uniform_int: [24, 34]}
drop_constraints:
  - retirement_year >= ten_year_deadline()
  - magi_2026() <= 205000
add_constraints:
  - balance_pre / (balance_pre + balance_taxable + balance_roth) >= 0.55
  - est_taxable_income(2026) <= 60800
label:
  scenarios:
    - {id: inherited_10yr, role: primary, expected: present, strength: clear}
    - {id: income_valley, role: primary, expected: present, strength: clear}
    - {id: rmd_pressure, role: secondary, expected: present}
  opportunities:
    - {scenario: inherited_10yr, action: spread_distributions, years: [2026, ten_year_deadline], size_per_year: [40000, 90000]}
    - {scenario: income_valley, action: convert, years: [2026, taxable_exhausted_year], size_per_year: [20000, 60000], note: the room left after inherited distributions}
  interactions:
    - {a: inherited_10yr, b: income_valley, type: competing}
```

## EA-7: early-retirement income gap with an income valley

Taxable money lasts three to four and a half years, long enough to open a valley, but still runs out before 59½.

```yaml
claim: EA
partner: IV
set:
  _taxable_years: {uniform: [3.0, 4.5]}
drop_constraints: []
add_constraints:
  - valley_years() >= 3
  - est_taxable_income(first_retired_year()) <= 60800
label:
  scenarios:
    - {id: early_access, role: primary, expected: present, strength: clear}
    - {id: income_valley, role: primary, expected: present, strength: clear}
    - {id: rmd_pressure, role: secondary, expected: present}
  opportunities:
    - {scenario: early_access, action: sepp_72t, years: [taxable_exhausted_year, age_59_5_year], size_per_year: [40000, 110000]}
    - {scenario: income_valley, action: convert, years: [retirement_year + 1, taxable_exhausted_year], size_per_year: [30000, 80000]}
  interactions:
    - {a: early_access, b: income_valley, type: competing}
```

## SR-7: shortfall risk with a bridge to Social Security

```yaml
claim: SR
partner: BR
set:
  birth_year: {uniform_int: [1963, 1965]}
  ss_age: {uniform: [62.0, 64.0]}
  ss_income: {uniform: [36000, 60000]}
drop_constraints: []
add_constraints:
  - claim_year() >= 2026
  - claim_year() > retirement_year
  - implied_household_pia() >= 3500
  - implied_household_pia() <= 8000
label:
  scenarios:
    - {id: shortfall_risk, role: primary, expected: present, strength: clear}
    - {id: ss_bridge, role: primary, expected: present, strength: clear}
  opportunities:
    - {scenario: shortfall_risk, action: reduce_spending, years: [2026, planning_year], size_per_year: [15000, 50000]}
    - {scenario: ss_bridge, action: delay_claim, years: [claim_year, birth_year + 70], note: delay to 70}
  interactions:
    - {a: shortfall_risk, b: ss_bridge, type: reinforcing}
```

## CU-7: catch-up gap with IRA phase-out pressure

One earner over $150,000, so the catch-up must be Roth and cannot lower MAGI.

```yaml
claim: CU
partner: RP
set:
  salary: {uniform: [255000, 270000]}
  contribution_hsa: {fixed: 0}
  balance_taxable: {uniform: [100000, 250000]}
  backdoor_roth_available: {fixed: true}
drop_constraints:
  - magi_2026() <= 222000
add_constraints:
  - magi_2026() >= 235000
  - magi_2026() <= 240000          # $10,000 under the NIIT line
label:
  scenarios:
    - {id: catch_up_gap, role: primary, expected: present, strength: clear}
    - {id: roth_phaseout, role: primary, expected: present, strength: clear}
  opportunities:
    - {scenario: catch_up_gap, action: raise_deferral, years: [2026, retirement_year], size_per_year: [5000, 11250], note: Roth catch-up because 2025 wages exceed 150000}
    - {scenario: roth_phaseout, action: backdoor_roth, years: [2026, retirement_year], size_per_year: [15000, 17200], note: an IRA for each spouse, with the 50+ catch-up}
  interactions:
    - {a: catch_up_gap, b: roth_phaseout, type: competing}
```

## TC-7: contribution room with a catch-up gap

A single saver aged 51 to 60 leaves both base room and the whole catch-up unused.

```yaml
claim: TC
partner: CU
set:
  birth_year: {uniform_int: [1966, 1975]}
  balance_pre: {uniform: [200000, 700000]}
  balance_taxable: {uniform: [100000, 400000]}
  contributions_taxable: {expr: "_cover * (_room + catch_up_amount(age(2026)))"}
drop_constraints: []
add_constraints: []
label:
  scenarios:
    - {id: capacity_room, role: primary, expected: present, strength: clear}
    - {id: catch_up_gap, role: primary, expected: present, strength: clear}
  opportunities:
    - {scenario: capacity_room, action: raise_deferral, years: [2026, retirement_year], size_per_year: [6000, 14000]}
    - {scenario: catch_up_gap, action: raise_deferral, years: [2026, retirement_year], size_per_year: [8000, 11250]}
  interactions:
    - {a: capacity_room, b: catch_up_gap, type: reinforcing}
```

## CC-7: compounded capacity with IRA phase-out pressure

MAGI sits between $233,000 and $243,000, just inside the phase-out pressure line and still in the 22% bracket.

```yaml
claim: CC
partner: RP
set:
  salary: {uniform: [275000, 300000]}
  spouse_salary_share: {uniform: [0.4, 0.5]}
  backdoor_roth_available: {fixed: true}
drop_constraints:
  - magi_2026() <= 222000
  - est_magi(birth_year + 63) <= 208000
add_constraints:
  - magi_2026() >= 233000
  - magi_2026() <= 243000
  - abs(est_magi(birth_year + 63) - 218000) >= 10000   # this couple is over the tier at 63
label:
  scenarios:
    - {id: capacity_overflow, role: primary, expected: present, strength: clear}
    - {id: roth_phaseout, role: primary, expected: present, strength: clear}
  opportunities:
    - {scenario: capacity_overflow, action: switch_deferrals_to_roth, years: [2026, retirement_year], size_per_year: [49000, 49000], note: tax paid from the taxable saving}
    - {scenario: roth_phaseout, action: backdoor_roth, years: [2026, retirement_year], size_per_year: [15000, 15000]}
  interactions:
    - {a: capacity_overflow, b: roth_phaseout, type: competing}
```

## RP-7: IRA phase-out pressure with contribution room

```yaml
claim: RP
partner: TC
set:
  _room: {uniform: [6000, 12000]}
  _cover: {uniform: [1.2, 2.5]}
  contribution_pre: {expr: "24500 - _room"}
  contribution_roth: {fixed: 0}
  contributions_taxable: {expr: "_room * _cover"}
drop_constraints: []
add_constraints: []
label:
  scenarios:
    - {id: roth_phaseout, role: primary, expected: present, strength: clear}
    - {id: capacity_room, role: primary, expected: present, strength: clear}
  opportunities:
    - {scenario: capacity_room, action: raise_deferral, years: [2026, retirement_year], size_per_year: [6000, 12000], note: pre-tax, which also lowers MAGI}
    - {scenario: roth_phaseout, action: backdoor_roth, years: [2026, retirement_year], size_per_year: [7500, 7500]}
  interactions:
    - {a: roth_phaseout, b: capacity_room, type: reinforcing}
```

## RM-7: RMD pressure with compounded capacity

Five to six working years at the full pre-tax limit, with brokerage saving that can pay for a Roth switch.

```yaml
claim: RM
partner: CC
set:
  birth_year: {uniform_int: [1965, 1966]}
  contributions_taxable: {uniform: [20000, 50000]}
drop_constraints: []
add_constraints:
  - contributions_taxable >= switch_tax()
  - marginal_bracket(2026) <= 0.22
label:
  scenarios:
    - {id: rmd_pressure, role: primary, expected: present, strength: clear}
    - {id: capacity_overflow, role: primary, expected: present, strength: clear}
  opportunities:
    - {scenario: rmd_pressure, action: convert, years: [claim_year, rmd_start_year], size_per_year: [60000, 150000], note: to the 22% top}
    - {scenario: capacity_overflow, action: switch_deferrals_to_roth, years: [2026, retirement_year], size_per_year: [24500, 24500], note: the catch-up is already Roth}
  interactions:
    - {a: rmd_pressure, b: capacity_overflow, type: reinforcing}
```

## GI-7: income floor gap with a bridge to Social Security

A single retiree claims early, so delaying to 70 is the first, cheapest step, and the annuity covers only what remains.

```yaml
claim: GI
partner: BR
set:
  birth_year: {uniform_int: [1962, 1964]}
  retirement_year: {uniform_int: [2024, 2026]}
  ss_age: {uniform: [62.0, 64.0]}
  ss_income: {uniform: [18000, 27000]}
  balance_pre: {uniform: [1100000, 1800000]}
drop_constraints:
  - funded_ratio() <= 0.88
add_constraints:
  - funded_ratio() <= 0.92
  - claim_year() >= 2026
  - claim_year() > retirement_year
label:
  scenarios:
    - {id: income_floor_gap, role: primary, expected: present, strength: clear}
    - {id: ss_bridge, role: primary, expected: present, strength: clear}
  opportunities:
    - {scenario: ss_bridge, action: delay_claim, years: [claim_year, birth_year + 70], note: delay to 70 first}
    - {scenario: income_floor_gap, action: buy_income_annuity, years: [2026, 2026], size_per_year: [4000, 20000], note: only the gap left after the delay}
  interactions:
    - {a: income_floor_gap, b: ss_bridge, type: sequencing}

```
