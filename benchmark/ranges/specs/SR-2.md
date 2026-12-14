```yaml
- Built from the SR P1 dials in references/claims.md, then the P2 settings.
```

```yaml
permutation: SR-2
claim: shortfall_risk
persona: newly_retired_couple
as_of: 2026-01
record_version: 0.1.0
helpers:
  _runway: {uniform: [0.5, 2.0]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {uniform_int: [2024, 2025]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1960, 1964]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [67.0, 70.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [100000, 200000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {uniform: [0.0, 0.5]}
  ss_income: {uniform: [40000, 70000]}
  expenses: {uniform: [64000, 90000]}
  health_expenses: {uniform: [12000, 20000]}
  balance_pre: {uniform: [900000, 1500000]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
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
- funded_ratio() >= 0.85
- funded_ratio() <= 0.90
- valley_years() <= 2
```

```yaml
plan_id_pattern: SR-2-{seed}
record_version: 0.1.0
scenarios:
- {id: shortfall_risk, role: primary, expected: present, strength: marginal}
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 96% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 78% of light-checker draws}
opportunities:
- {scenario: shortfall_risk, action: reduce_spending, years: [2026, planning_year], size_per_year: [20000, 60000]}
interactions: []
difficulty: 2
traps: []
expected_verdict: marginal
```
