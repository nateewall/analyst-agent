```yaml
- Built from the GI P1 dials in references/claims.md, then the P4 settings.
- 'P4: flipped to married.'
```

```yaml
permutation: GI-4
claim: income_floor_gap
persona: single_retiree (flipped to married)
as_of: 2026-01
record_version: 0.1.0
helpers:
  _runway: {uniform: [1.0, 2.5]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {uniform_int: [2023, 2025]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1958, 1962]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [67.0, 70.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [80000, 150000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [35000.0, 54000.0]}
  expenses: {uniform: [96000.0, 131000.0]}
  health_expenses: {uniform: [11000.0, 19000.0]}
  balance_pre: {uniform: [1600000.0, 2560000.0]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [0.0, 160000.0]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {fixed: true}
  profit_share_percent: {fixed: 0}
  match_percent: {fixed: 0}
  balance_hsa: {uniform: [0.0, 32000.0]}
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
plan_id_pattern: GI-4-{seed}
record_version: 0.1.0
scenarios:
- id: income_floor_gap
  role: primary
  expected: present
  strength: marginal
  note: household flip; thresholds rescaled, confirm with checker
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 100% of light-checker draws}
opportunities:
- scenario: income_floor_gap
  action: buy_income_annuity
  years: [2026, 2026]
  size_per_year: [10000, 40000]
  note: inflation-adjusted income bought in the first retired year; claim Social Security at 70 first if claiming earlier
interactions: []
difficulty: 2
traps: []
expected_verdict: marginal
```
