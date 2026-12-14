```yaml
- Built from the CU P1 dials in references/claims.md, then the P7 settings.
- 'P7: composite with RP from references/composites.md.'
```

```yaml
permutation: CU-7
claim: catch_up_gap
persona: pre_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [65, 67]}
  _gap_share: {uniform: [0.0, 1.0]}
  _gap: {expr: 5000 + _gap_share * (catch_up_amount(age(2026)) - 5000)}
  _cover: {uniform: [1.2, 3.0]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1963, 1974]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [67.0, 68.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [255000, 270000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [50000, 85000]}
  expenses: {uniform: [65000, 100000]}
  health_expenses: {uniform: [12000, 18000]}
  balance_pre: {uniform: [400000, 900000]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: 24500 + (0 if roth_catch_up_required(p1) else catch_up_amount(age(2026)) - _gap)}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {expr: catch_up_amount(age(2026)) - _gap if roth_catch_up_required(p1) else 0}
  backdoor_roth_available: {fixed: true}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {fixed: 0}
  balance_taxable: {uniform: [100000, 250000]}
  contributions_taxable: {expr: _gap * _cover}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- projected_pre(birth_year + 65) <= 1300000
- valley_years() <= 2
- funded_ratio() <= 0.75
- magi_2026() >= 235000
- magi_2026() <= 240000
```

```yaml
plan_id_pattern: CU-7-{seed}
record_version: 0.1.0
scenarios:
- {id: catch_up_gap, role: primary, expected: present, strength: clear}
- {id: roth_phaseout, role: primary, expected: present, strength: clear}
opportunities:
- scenario: catch_up_gap
  action: raise_deferral
  years: [2026, retirement_year]
  size_per_year: [5000, 11250]
  note: Roth catch-up because 2025 wages exceed 150000
- scenario: roth_phaseout
  action: backdoor_roth
  years: [2026, retirement_year]
  size_per_year: [15000, 17200]
  note: an IRA for each spouse
  with the 50+ catch-up: null
interactions:
- {a: catch_up_gap, b: roth_phaseout, type: competing}
difficulty: 2
traps: []
expected_verdict: accepted
```
