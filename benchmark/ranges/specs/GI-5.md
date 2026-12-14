```yaml
- Built from the GI P1 dials in references/claims.md, then the P5 settings.
- 'P5: high-tax state; the claim stays present and state tax changes the opportunity''s size.'
```

```yaml
permutation: GI-5
claim: income_floor_gap
persona: single_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _runway: {uniform: [1.0, 2.5]}
fields:
  retirement_year: {uniform_int: [2023, 2025]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1958, 1962]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [67.0, 70.0]}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [80000, 150000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [22000, 34000]}
  expenses: {uniform: [60000, 82000]}
  health_expenses: {uniform: [7000, 12000]}
  balance_pre: {uniform: [1000000, 1600000]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {fixed: true}
  profit_share_percent: {fixed: 0}
  match_percent: {fixed: 0}
  balance_hsa: {uniform: [0, 20000]}
  contribution_hsa: {fixed: 0}
  balance_taxable: {expr: _runway * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- guaranteed_coverage() <= 0.45
- funded_ratio() >= 0.78
- funded_ratio() <= 0.88
- valley_years() <= 2
```

```yaml
plan_id_pattern: GI-5-{seed}
record_version: 0.1.0
scenarios:
- id: income_floor_gap
  role: primary
  expected: present
  strength: clear
  note: state flip; size range changes
- {id: shortfall_risk, role: secondary, expected: present, note: confirm with checker; fired in 96% of light-checker draws}
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 100% of light-checker draws}
opportunities:
- scenario: income_floor_gap
  action: buy_income_annuity
  years: [2026, 2026]
  size_per_year: [6000, 25000]
  note: inflation-adjusted income bought in the first retired year; claim Social Security at 70 first if claiming earlier
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
