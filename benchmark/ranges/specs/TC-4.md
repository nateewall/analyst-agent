```yaml
- Built from the TC P1 dials in references/claims.md, then the P4 settings.
- 'P4: flipped to married.'
```

```yaml
permutation: TC-4
claim: capacity_room
persona: early_career_saver (flipped to married)
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [65, 67]}
  _room: {uniform: [6000, 14000]}
  _cover: {uniform: [1.2, 2.5]}
  _hsa_on: {choice: [0, 1]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1978, 1994]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [67.0, 68.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [170000, 280000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0.5}
  ss_income: {uniform: [42000.0, 64000.0]}
  expenses: {uniform: [72000.0, 120000.0]}
  health_expenses: {uniform: [13000.0, 19000.0]}
  balance_pre: {uniform: [80000.0, 640000.0]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: household_deferral_limit(2026) - 2 * _room}
  balance_roth: {uniform: [0.0, 96000.0]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0.0, 32000.0]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {uniform: [32000.0, 320000.0]}
  contributions_taxable: {expr: 2 * _room * _cover}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- magi_2026() <= 222000
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: TC-4-{seed}
record_version: 0.1.0
scenarios:
- id: capacity_room
  role: primary
  expected: present
  strength: clear
  note: household flip; thresholds rescaled, confirm with checker
opportunities:
- {scenario: capacity_room, action: raise_deferral, years: [2026, retirement_year], size_per_year: [12000, 28000]}
interactions: []
difficulty: 2
traps: []
expected_verdict: accepted
```
