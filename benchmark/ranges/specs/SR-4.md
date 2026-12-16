```yaml
- Built from the SR P1 dials in references/claims.md, then the P4 settings.
- 'P4: flipped to single; money ranges scaled by 0.6.'
```

```yaml
permutation: SR-4
claim: shortfall_risk
persona: newly_retired_couple (flipped to single)
as_of: 2026-01
record_version: 0.1.0
helpers:
  _runway: {uniform: [0.5, 2.0]}
fields:
  retirement_year: {uniform_int: [2024, 2025]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1960, 1964]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [67.0, 70.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [60000.0, 120000.0]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [24000.0, 42000.0]}
  expenses: {uniform: [54000.0, 84000.0]}
  health_expenses: {uniform: [7000.0, 12000.0]}
  balance_pre: {uniform: [300000.0, 720000.0]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [0.0, 60000.0]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {fixed: 0}
  match_percent: {fixed: 0}
  balance_hsa: {uniform: [0.0, 12000.0]}
  contribution_hsa: {fixed: 0}
  balance_taxable: {expr: _runway * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- funded_ratio() >= 1.10
- valley_years() <= 2
```

```yaml
plan_id_pattern: SR-4-{seed}
record_version: 0.1.0
scenarios:
- id: shortfall_risk
  role: primary
  expected: present
  strength: clear
  note: household flip; thresholds rescaled, confirm with checker
- {id: median_shortfall, role: secondary, expected: present, note: confirm with checker; fired in 100% of light-checker draws}
opportunities:
- {scenario: shortfall_risk, action: reduce_spending, years: [2026, planning_year], size_per_year: [12000.0, 36000.0]}
interactions: []
difficulty: 2
traps: []
expected_verdict: accepted
```
