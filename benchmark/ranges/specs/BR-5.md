```yaml
- Built from the BR P1 dials in references/claims.md, then the P5 settings.
- 'P5: high-tax state; the claim stays present and state tax changes the opportunity''s size.'
```

```yaml
permutation: BR-5
claim: ss_bridge
persona: newly_retired_couple
as_of: 2026-01
record_version: 0.1.0
helpers:
  _cover: {uniform: [1.0, 1.5]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {uniform_int: [2024, 2026]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1963, 1965]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [62.0, 64.0]}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [120000, 220000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {uniform: [0.0, 0.5]}
  ss_income: {uniform: [36000, 65000]}
  expenses: {uniform: [65000, 100000]}
  health_expenses: {uniform: [10000, 18000]}
  balance_pre: {uniform: [1000000, 1800000]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  profit_share_percent: {fixed: 0}
  match_percent: {fixed: 0}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {fixed: 0}
  balance_taxable: {expr: _cover * (70 - ss_age) * 0.6 * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- claim_year() >= 2026
- claim_year() > retirement_year
- implied_household_pia() >= 3500
- implied_household_pia() <= 8000
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: BR-5-{seed}
record_version: 0.1.0
scenarios:
- id: ss_bridge
  role: primary
  expected: present
  strength: clear
  note: state flip; size range changes
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 76% of light-checker draws}
opportunities:
- {scenario: ss_bridge, action: delay_claim, years: [claim_year, birth_year + 70], note: 'delay to 70 and bridge from taxable, then pre-tax'}
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
