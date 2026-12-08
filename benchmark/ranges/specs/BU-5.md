```yaml
- Built from the BU P1 dials in references/claims.md, then the P5 settings.
- 'P5: high-tax state; the claim stays present and state tax changes the opportunity''s size.'
```

```yaml
permutation: BU-5
claim: bracket_usage
persona: widowed_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _taxable_years: {uniform: [0.0, 0.5]}
fields:
  retirement_year: {uniform_int: [2018, 2023]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1956, 1959]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [66.5, 67.0]}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: widowed}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [60000, 120000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [40000, 48000]}
  expenses: {uniform: [84000, 92000]}
  health_expenses: {uniform: [7000, 9000]}
  balance_pre: {uniform: [650000, 950000]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [500000, 850000]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {fixed: 0}
  match_percent: {fixed: 0}
  balance_hsa: {uniform: [0, 15000]}
  contribution_hsa: {fixed: 0}
  balance_taxable: {expr: _taxable_years * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- est_taxable_income(2027) - 50400 >= 14000
- est_taxable_income(2027) - 50400 <= 26000
- est_magi(2027) <= 99000
- taxable_ss(2027) >= 0.85 * ss_income - 1
- pretax_exhausted_year() <= planning_year - 5
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: BU-5-{seed}
record_version: 0.1.0
scenarios:
- id: bracket_usage
  role: primary
  expected: present
  strength: clear
  note: state flip; size range changes
opportunities:
- {scenario: bracket_usage, action: cap_pretax_at_boundary, years: [taxable_exhausted_year, pretax_exhausted_year], size_per_year: [14000, 32000]}
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
