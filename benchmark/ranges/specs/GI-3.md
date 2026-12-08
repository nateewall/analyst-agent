```yaml
- Built from the GI P1 dials in references/claims.md, then the P3 settings.
```

```yaml
permutation: GI-3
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
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [80000, 150000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [38000, 48000]}
  expenses: {uniform: [62000, 76000]}
  health_expenses: {uniform: [7000, 12000]}
  balance_pre: {uniform: [650000, 1200000]}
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
- guaranteed_coverage() >= 0.55
- guaranteed_coverage() <= 0.65
- funded_ratio() >= 0.72
- funded_ratio() <= 0.82
- valley_years() <= 2
```

```yaml
plan_id_pattern: GI-3-{seed}
record_version: 0.1.0
scenarios:
- {id: income_floor_gap, role: primary, expected: absent}
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 100% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 100% of light-checker draws}
opportunities: []
interactions: []
difficulty: 3
traps: []
expected_verdict: accepted
```
