```yaml
- Built from the BR P1 dials in references/claims.md, then the P7 settings.
- 'P7: composite with IV from references/composites.md.'
```

```yaml
permutation: BR-7
claim: ss_bridge
persona: newly_retired_couple
as_of: 2026-01
record_version: 0.1.0
helpers:
  _cover: {uniform: [1.0, 1.5]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {uniform_int: [2024, 2025]}
  planning_year: {expr: birth_year + 95}
  birth_year: {fixed: 1965}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [64.0, 65.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [120000, 220000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {uniform: [0.0, 0.5]}
  ss_income: {uniform: [42000, 72000]}
  expenses: {uniform: [65000, 100000]}
  health_expenses: {uniform: [10000, 18000]}
  balance_pre: {uniform: [1200000, 2000000]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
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
- funded_ratio() <= 0.75
- valley_years() >= 3
- est_taxable_income(2026) <= 60800
- balance_pre / (balance_pre + balance_taxable + balance_roth) >= 0.55
```

```yaml
plan_id_pattern: BR-7-{seed}
record_version: 0.1.0
scenarios:
- {id: ss_bridge, role: primary, expected: present, strength: clear}
- {id: income_valley, role: primary, expected: present, strength: clear}
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 100% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 80% of light-checker draws}
opportunities:
- {scenario: ss_bridge, action: delay_claim, years: [claim_year, birth_year + 70], note: delay to 70}
- scenario: income_valley
  action: bridge_from_pretax
  years:
  - 2026
  - birth_year + 70
  size_per_year: [40000, 90000]
  note: pre-tax draws fund the bridge and fill the valley brackets
interactions:
- {a: ss_bridge, b: income_valley, type: reinforcing}
difficulty: 2
traps: []
expected_verdict: accepted
```
