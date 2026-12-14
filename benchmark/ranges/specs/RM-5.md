```yaml
- Built from the RM P1 dials in references/claims.md, then the P5 settings.
- 'P5: high-tax state; the claim stays present and state tax changes the opportunity''s size.'
```

```yaml
permutation: RM-5
claim: rmd_pressure
persona: pre_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _hsa_on: {choice: [0, 1]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {expr: birth_year + 66}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1962, 1966]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {fixed: 67.0}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [160000, 240000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [60000, 95000]}
  expenses: {uniform: [100000, 150000]}
  health_expenses: {uniform: [12000, 18000]}
  balance_pre: {uniform: [2500000, 4000000]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: pretax_limit(2026)}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {expr: required_roth_catch_up(2026)}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.04]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {uniform: [100000, 400000]}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- rmd_year_magi() >= 230000
- magi_2026() <= 205000
- taxable_exhausted_year() < rmd_start_year()
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: RM-5-{seed}
record_version: 0.1.0
scenarios:
- id: rmd_pressure
  role: primary
  expected: present
  strength: clear
  note: state flip; size range changes
opportunities:
- scenario: rmd_pressure
  action: convert
  years: [claim_year, rmd_start_year]
  size_per_year: [60000, 150000]
  note: to the 22% top
- scenario: rmd_pressure
  action: buy_qlac
  years:
  - retirement_year + 1
  - rmd_start_year
  size_per_year: [100000, 210000]
  note: one-time premium of up to the QLAC limit; an alternative to conversions
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
