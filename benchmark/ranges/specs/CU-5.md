```yaml
- Built from the CU P1 dials in references/claims.md, then the P5 settings.
- 'P5: high-tax state; the claim stays present and state tax changes the opportunity''s size.'
```

```yaml
permutation: CU-5
claim: catch_up_gap
persona: pre_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [65, 67]}
  _gap_share: {uniform: [0.0, 1.0]}
  _gap: {expr: 5000 + _gap_share * (catch_up_amount(age(2026)) - 5000)}
  _cover: {uniform: [1.2, 3.0]}
  _hsa_on: {choice: [0, 1]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1963, 1974]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [67.0, 68.0]}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [120000, 250000]}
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
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {uniform: [100000, 400000]}
  contributions_taxable: {expr: _gap * _cover}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- magi_2026() <= 222000
- projected_pre(birth_year + 65) <= 1300000
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: CU-5-{seed}
record_version: 0.1.0
scenarios:
- id: catch_up_gap
  role: primary
  expected: present
  strength: clear
  note: state flip; size range changes
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 74% of light-checker draws}
opportunities:
- scenario: catch_up_gap
  action: raise_deferral
  years: [2026, retirement_year]
  size_per_year: [5000, 11250]
  note: catch-up must be Roth when salary exceeds 150000 (2025 FICA wages)
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
