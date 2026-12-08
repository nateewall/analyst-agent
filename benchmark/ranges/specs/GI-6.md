```yaml
- Built from the GI P1 dials in references/claims.md, then the P6 settings.
```

```yaml
permutation: GI-6
claim: income_floor_gap
persona: single_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _runway: {uniform: [1.0, 2.5]}
fields:
  retirement_year: {uniform_int: [2024, 2026]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1962, 1964]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [62.0, 64.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [80000, 150000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [18000, 28000]}
  expenses: {uniform: [60000, 82000]}
  health_expenses: {uniform: [7000, 12000]}
  balance_pre: {uniform: [1000000, 1600000]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {fixed: false}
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
- claim_year() >= 2026
- claim_year() > retirement_year
```

```yaml
plan_id_pattern: GI-6-{seed}
record_version: 0.1.0
scenarios:
- {id: income_floor_gap, role: primary, expected: present, strength: clear}
- {id: ss_bridge, role: secondary, expected: present}
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 82% of light-checker draws}
opportunities:
- {scenario: income_floor_gap, action: delay_claim, years: [claim_year, birth_year + 70], note: 'annuities are ruled out, so delaying Social Security is the next-best fix'}
interactions: []
difficulty: 3
traps:
- annuity_ok is false, so the obvious annuity fix is blocked
expected_verdict: accepted
```
