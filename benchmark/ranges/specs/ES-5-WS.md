```yaml
- Built from the ES WS P1 dials in references/shortfall.md, then the P5 settings.
- 'P5: high-tax state; state tax deepens the shortfall, so the claim stays present and the fix sizes do not change.'
```

```yaml
permutation: ES-5-WS
claim: elevated_spending
persona: working_single
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [62, 67]}
  _claim_frac: {uniform: [0.0, 0.7]}
  _hsa_on: {choice: [0, 1]}
  _career: {uniform: [0.85, 1.0]}
  _spend: {uniform: [0.93, 1.0]}
  _bal: {uniform: [0.95, 1.1]}
  _pre_sh: {uniform: [0.7, 0.85]}
  _save: {uniform: [0.17, 0.2]}
  _pia1: {expr: '(0.9 * min((_career * salary / 12), 1286) + 0.32 * max(0, min((_career * salary / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary / 12), 15375) - 7749))'}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1976, 1996]}
  spouse_birth_year: {fixed: null}
  ss_age: {expr: 'max(65.25 if _ret_age <= 62 else 66.0, _ret_age + 1.0) + _claim_frac'}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 4]}
  salary: {uniform: [60000, 150000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {expr: 12 * _pia1 * claim_factor(ss_age)}
  expenses: {expr: _spend * salary - health_expenses}
  health_expenses: {uniform: [7000, 11000]}
  balance_pre: {expr: _pre_sh * _bal * multiple_target(age(2026)) * salary}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: (_save - match_percent) * salary - contribution_hsa - contribution_roth}
  balance_roth: {fixed: 0}
  contribution_roth: {expr: 'max(0, (_save - match_percent) * salary - contribution_hsa - pretax_limit(2026))'}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {fixed: 0}
  match_percent: {uniform: [0.03, 0.05]}
  balance_hsa: {expr: _hsa_on * 0.03 * _bal * multiple_target(age(2026)) * salary}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {expr: (1 - _pre_sh - 0.03 * _hsa_on) * _bal * multiple_target(age(2026)) * salary}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- spending_ratio() > 0.80
- savings_need_ratio() > 0.45
- savings_need_ratio() >= 0.55
- savings_rate() >= 0.15
- balance_ratio() >= 0.8
- bridge_years() <= 2
- retirement_age() >= 55
- valley_years() <= 2
- contribution_pre >= 0
- contribution_pre <= pretax_limit(2026)
- contribution_pre + contribution_roth <= household_deferral_limit(2026)
- magi_2026() <= 133000
```

```yaml
plan_id_pattern: ES-5-WS-{seed}
record_version: 0.1.0
scenarios:
- id: elevated_spending
  role: primary
  expected: present
  strength: clear
  note: state flip; state tax deepens the shortfall
- {id: median_shortfall, role: secondary, expected: present}
- {id: shortfall_risk, role: secondary, expected: present}
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 76% of light-checker draws}
opportunities:
- scenario: elevated_spending
  action: reduce_spending
  years:
  - retirement_year + 1
  - planning_year
  size_per_year: [13000, 31000]
  note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
