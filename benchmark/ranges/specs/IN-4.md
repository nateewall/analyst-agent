```yaml
- Built from the IN P1 dials in references/claims.md, then the P4 settings.
- 'P4: flipped to single; money ranges scaled by 0.6.'
```

```yaml
permutation: IN-4
claim: inherited_10yr
persona: inheritance_received (flipped to single)
as_of: 2026-01
record_version: 0.1.0
helpers:
  _owner_gap: {uniform_int: [24, 36]}
  _ret_age: {uniform_int: [64, 66]}
  _hsa_on: {choice: [0, 1]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1968, 1978]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [67.0, 68.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [60000.0, 102000.0]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [30000.0, 51000.0]}
  expenses: {uniform: [54000.0, 78000.0]}
  health_expenses: {uniform: [7000.0, 12000.0]}
  balance_pre: {uniform: [120000.0, 420000.0]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: pretax_limit(2026)}
  balance_roth: {uniform: [0.0, 60000.0]}
  contribution_roth: {expr: required_roth_catch_up(2026)}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0.0, 18000.0]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {uniform: [30000.0, 180000.0]}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {uniform: [420000.0, 720000.0]}
  original_owner_birth_year: {expr: birth_year - _owner_gap}
  original_owner_deceased_year: {uniform_int: [2024, 2026]}
constraints:
- retirement_year >= ten_year_deadline()
- owner_rmds_begun()
- magi_2026() <= 130000
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: IN-4-{seed}
record_version: 0.1.0
scenarios:
- id: inherited_10yr
  role: primary
  expected: present
  strength: clear
  note: household flip; thresholds rescaled, confirm with checker
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 92% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 98% of light-checker draws}
opportunities:
- {scenario: inherited_10yr, action: spread_distributions, years: [2026, ten_year_deadline], size_per_year: [42000, 84000]}
interactions: []
difficulty: 2
traps: []
expected_verdict: accepted
```
