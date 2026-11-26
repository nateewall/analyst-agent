```yaml
- Built from the BU P1 dials in references/claims.md, then the P7 settings.
- 'P7: composite with IN from references/composites.md.'
```

```yaml
permutation: BU-7
claim: bracket_usage
persona: widowed_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _taxable_years: {uniform: [0.0, 0.5]}
  _owner_gap: {uniform_int: [22, 30]}
fields:
  retirement_year: {uniform_int: [2018, 2023]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1956, 1959]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [66.5, 67.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: widowed}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [60000, 120000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [38000, 46000]}
  expenses: {uniform: [78000, 88000]}
  health_expenses: {uniform: [7000, 9000]}
  balance_pre: {uniform: [600000, 900000]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [450000, 800000]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  profit_share_percent: {fixed: 0}
  match_percent: {fixed: 0}
  balance_hsa: {uniform: [0, 15000]}
  contribution_hsa: {fixed: 0}
  balance_taxable: {expr: _taxable_years * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {uniform: [150000, 350000]}
  original_owner_birth_year: {expr: birth_year - _owner_gap}
  original_owner_deceased_year: {uniform_int: [2024, 2026]}
constraints:
- est_taxable_income(2027) - 50400 >= 6000
- est_taxable_income(2027) - 50400 <= 20000
- est_magi(2027) <= 99000
- taxable_ss(2027) >= 0.85 * ss_income - 1
- pretax_exhausted_year() <= planning_year - 5
- funded_ratio() <= 0.75
- owner_rmds_begun()
```

```yaml
plan_id_pattern: BU-7-{seed}
record_version: 0.1.0
scenarios:
- {id: bracket_usage, role: primary, expected: present, strength: clear}
- {id: inherited_10yr, role: primary, expected: present, strength: clear}
opportunities:
- {scenario: bracket_usage, action: cap_pretax_at_boundary, years: [taxable_exhausted_year, pretax_exhausted_year], size_per_year: [6000, 20000]}
- {scenario: inherited_10yr, action: spread_distributions, years: [2026, ten_year_deadline], size_per_year: [20000, 45000]}
interactions:
- {a: bracket_usage, b: inherited_10yr, type: competing}
difficulty: 2
traps: []
expected_verdict: accepted
```
