```yaml
- Built from the EA P1 dials in references/claims.md, then the P4 settings.
- 'P4: flipped to single; money ranges scaled by 0.6.'
```

```yaml
permutation: EA-4
claim: early_access
persona: early_retiree (flipped to single)
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [50, 53]}
  _taxable_years: {uniform: [0.5, 2.0]}
  _hsa_on: {choice: [0, 1]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1974, 1977]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [67.0, 70.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [90000.0, 156000.0]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [30000.0, 48000.0]}
  expenses: {uniform: [42000.0, 66000.0]}
  health_expenses: {uniform: [8000.0, 13000.0]}
  balance_pre: {uniform: [1500000.0, 2100000.0]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: pretax_limit(2026)}
  balance_roth: {uniform: [0.0, 90000.0]}
  contribution_roth: {expr: required_roth_catch_up(2026)}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0.0, 24000.0]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {expr: _taxable_years * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- balance_pre >= 0.75 * (balance_pre + balance_taxable + balance_roth + balance_hsa)
- penalty_free_years() <= age_59_5_year() - first_retired_year() - 1
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: EA-4-{seed}
record_version: 0.1.0
scenarios:
- id: early_access
  role: primary
  expected: present
  strength: clear
  note: household flip; thresholds rescaled, confirm with checker
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 84% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 72% of light-checker draws}
opportunities:
- {scenario: early_access, action: sepp_72t, years: [taxable_exhausted_year, age_59_5_year], size_per_year: [24000, 66000]}
interactions: []
difficulty: 2
traps: []
expected_verdict: accepted
```
