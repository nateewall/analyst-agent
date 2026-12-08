```yaml
- Built from the CC P1 dials in references/claims.md, then the P4 settings.
- 'P4: flipped to single; money ranges scaled by 0.6.'
```

```yaml
permutation: CC-4
claim: capacity_overflow
persona: peak_earning_couple (flipped to single)
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [65, 66]}
  _hsa_on: {choice: [0, 1]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1982, 1986]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [67.0, 68.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [100000, 146000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [42000.0, 60000.0]}
  expenses: {uniform: [66000.0, 96000.0]}
  health_expenses: {uniform: [8000.0, 13000.0]}
  balance_pre: {uniform: [180000.0, 540000.0]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: pretax_limit(2026)}
  balance_roth: {uniform: [0.0, 30000.0]}
  contribution_roth: {expr: required_roth_catch_up(2026)}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.04]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0.0, 18000.0]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {uniform: [60000.0, 240000.0]}
  contributions_taxable: {uniform: [10000, 30000]}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- contributions_taxable >= switch_tax()
- marginal_bracket(2026) <= 0.22
- magi_2026() <= 133000
- abs(est_magi(birth_year + 63) - 109000) >= 10000
- abs(rmd_year_magi() - 109000) >= 10000
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: CC-4-{seed}
record_version: 0.1.0
scenarios:
- id: capacity_overflow
  role: primary
  expected: present
  strength: clear
  note: household flip; thresholds rescaled, confirm with checker
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 100% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 100% of light-checker draws}
opportunities:
- scenario: capacity_overflow
  action: switch_deferrals_to_roth
  years: [2026, retirement_year]
  size_per_year: [24500, 24500]
  note: tax paid from the taxable saving
interactions: []
difficulty: 2
traps: []
expected_verdict: accepted
```
