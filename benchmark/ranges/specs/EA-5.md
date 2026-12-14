```yaml
- Built from the EA P1 dials in references/claims.md, then the P5 settings.
- 'P5: high-tax state; the claim stays present and state tax changes the opportunity''s size.'
```

```yaml
permutation: EA-5
claim: early_access
persona: early_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [50, 53]}
  _taxable_years: {uniform: [0.5, 2.0]}
  _hsa_on: {choice: [0, 1]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1974, 1977]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [67.0, 70.0]}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [150000, 260000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {uniform: [0.0, 0.4]}
  ss_income: {uniform: [50000, 80000]}
  expenses: {uniform: [70000, 110000]}
  health_expenses: {uniform: [14000, 22000]}
  balance_pre: {uniform: [2500000, 3500000]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: pretax_limit(2026)}
  balance_roth: {uniform: [0, 150000]}
  contribution_roth: {expr: required_roth_catch_up(2026)}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 40000]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {expr: _taxable_years * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- balance_pre >= 0.75 * (balance_pre + balance_taxable + balance_roth + balance_hsa)
- penalty_free_years() <= age_59_5_year() - first_retired_year() - 1
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: EA-5-{seed}
record_version: 0.1.0
scenarios:
- id: early_access
  role: primary
  expected: present
  strength: clear
  note: state flip; size range changes
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 82% of light-checker draws}
opportunities:
- {scenario: early_access, action: sepp_72t, years: [taxable_exhausted_year, age_59_5_year], size_per_year: [40000, 110000]}
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
