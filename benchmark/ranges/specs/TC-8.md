```yaml
- Built from the TC P1 dials in references/claims.md, then the P8 settings.
- 'P8: contributions_taxable is missing; its P1 range is drawn as the helper _contributions_taxable so the hidden household keeps the claim.'
```

```yaml
permutation: TC-8
claim: capacity_room
persona: early_career_saver
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [65, 67]}
  _room: {uniform: [6000, 14000]}
  _cover: {uniform: [1.2, 2.5]}
  _hsa_on: {choice: [0, 1]}
  _contributions_taxable: {expr: _room * _cover}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1978, 1994]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [67.0, 68.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [85000, 140000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [26000, 40000]}
  expenses: {uniform: [45000, 75000]}
  health_expenses: {uniform: [8000, 12000]}
  balance_pre: {uniform: [50000, 400000]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: 24500 - _room}
  balance_roth: {uniform: [0, 60000]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 20000]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {uniform: [20000, 200000]}
  contributions_taxable: {missing: true}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- magi_2026() <= 133000
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: TC-8-{seed}
record_version: 0.1.0
scenarios:
- {id: capacity_room, role: primary, expected: present, strength: clear}
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 86% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 70% of light-checker draws}
opportunities: []
interactions: []
difficulty: 3
traps: []
expected_verdict: needs_data
```
