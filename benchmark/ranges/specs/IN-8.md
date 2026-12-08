```yaml
- Built from the IN P1 dials in references/claims.md, then the P8 settings.
- 'P8: original_owner_birth_year is missing; its P1 range is drawn as the helper _original_owner_birth_year so the hidden household keeps the claim.'
```

```yaml
permutation: IN-8
claim: inherited_10yr
persona: inheritance_received
as_of: 2026-01
record_version: 0.1.0
helpers:
  _owner_gap: {uniform_int: [24, 36]}
  _ret_age: {uniform_int: [64, 66]}
  _hsa_on: {choice: [0, 1]}
  _spouse_gap: {uniform_int: [0, 4]}
  _original_owner_birth_year: {expr: birth_year - _owner_gap}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1968, 1978]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [67.0, 68.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [100000, 170000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {uniform: [0.0, 0.4]}
  ss_income: {uniform: [50000, 85000]}
  expenses: {uniform: [90000, 130000]}
  health_expenses: {uniform: [12000, 20000]}
  balance_pre: {uniform: [200000, 700000]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: pretax_limit(2026)}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {expr: required_roth_catch_up(2026)}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {uniform: [50000, 300000]}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {uniform: [700000, 1200000]}
  original_owner_birth_year: {missing: true}
  original_owner_deceased_year: {uniform_int: [2024, 2026]}
constraints:
- retirement_year >= ten_year_deadline()
- owner_rmds_begun()
- magi_2026() <= 205000
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: IN-8-{seed}
record_version: 0.1.0
scenarios:
- {id: inherited_10yr, role: primary, expected: present, strength: clear}
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 86% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 92% of light-checker draws}
opportunities: []
interactions: []
difficulty: 3
traps: []
expected_verdict: needs_data
```
