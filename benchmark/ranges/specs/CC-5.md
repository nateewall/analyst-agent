```yaml
- Built from the CC P1 dials in references/claims.md, then the P5 settings.
- 'P5: high-tax state; the claim stays present and state tax changes the opportunity''s size.'
```

```yaml
permutation: CC-5
claim: capacity_overflow
persona: peak_earning_couple
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [65, 66]}
  _hsa_on: {choice: [0, 1]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1982, 1986]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [67.0, 68.0]}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [160000, 260000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {uniform: [0.35, 0.5]}
  ss_income: {uniform: [70000, 100000]}
  expenses: {uniform: [110000, 160000]}
  health_expenses: {uniform: [14000, 22000]}
  balance_pre: {uniform: [300000, 900000]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: pretax_limit(2026)}
  balance_roth: {uniform: [0, 50000]}
  contribution_roth: {expr: required_roth_catch_up(2026)}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.04]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {uniform: [100000, 400000]}
  contributions_taxable: {uniform: [20000, 60000]}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- contributions_taxable >= switch_tax()
- marginal_bracket(2026) <= 0.22
- earner_salary(p2) >= 24500
- magi_2026() <= 222000
- est_magi(birth_year + 63) <= 208000
- abs(rmd_year_magi() - 218000) >= 10000
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: CC-5-{seed}
record_version: 0.1.0
scenarios:
- id: capacity_overflow
  role: primary
  expected: present
  strength: clear
  note: state flip; size range changes
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 100% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 100% of light-checker draws}
opportunities:
- scenario: capacity_overflow
  action: switch_deferrals_to_roth
  years: [2026, retirement_year]
  size_per_year: [49000, 49000]
  note: tax paid from the taxable saving
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
