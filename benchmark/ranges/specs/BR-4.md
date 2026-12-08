```yaml
- Built from the BR P1 dials in references/claims.md, then the P4 settings.
- 'P4: flipped to single; money ranges scaled by 0.6.'
```

```yaml
permutation: BR-4
claim: ss_bridge
persona: newly_retired_couple (flipped to single)
as_of: 2026-01
record_version: 0.1.0
helpers:
  _cover: {uniform: [1.0, 1.5]}
fields:
  retirement_year: {uniform_int: [2024, 2026]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1963, 1965]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [62.0, 64.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [72000.0, 132000.0]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [22000.0, 39000.0]}
  expenses: {uniform: [39000.0, 60000.0]}
  health_expenses: {uniform: [6000.0, 11000.0]}
  balance_pre: {uniform: [600000.0, 1080000.0]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [0.0, 60000.0]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {fixed: 0}
  match_percent: {fixed: 0}
  balance_hsa: {uniform: [0.0, 18000.0]}
  contribution_hsa: {fixed: 0}
  balance_taxable: {expr: _cover * (70 - ss_age) * 0.6 * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- claim_year() >= 2026
- claim_year() > retirement_year
- implied_household_pia() >= 1800
- implied_household_pia() <= 4200
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: BR-4-{seed}
record_version: 0.1.0
scenarios:
- id: ss_bridge
  role: primary
  expected: present
  strength: clear
  note: household flip; thresholds rescaled, confirm with checker
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 74% of light-checker draws}
opportunities:
- {scenario: ss_bridge, action: delay_claim, years: [claim_year, birth_year + 70], note: 'delay to 70 and bridge from taxable, then pre-tax'}
interactions: []
difficulty: 2
traps: []
expected_verdict: accepted
```
