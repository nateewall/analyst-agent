```yaml
- Built from the ES PM-H P1 dials in references/shortfall.md, then the P2 settings.
```

```yaml
permutation: ES-2-PM-H
claim: elevated_spending
persona: pre_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _age: {uniform_int: [57, 63]}
  _ret_lo: {expr: 'max(62, _age + 0)'}
  _ret_hi: {expr: 'min(67, _age + 5)'}
  _u: {uniform: [0.0, 0.999]}
  _ret_age: {expr: _ret_lo + floor(_u * (_ret_hi - _ret_lo + 1))}
  _claim_frac: {uniform: [0.0, 0.7]}
  _hsa_on: {choice: [0, 1]}
  _career: {uniform: [0.85, 1.0]}
  _over: {uniform: [0.005, 0.06]}
  _spend: {expr: '(1 + _over) * max(0.80, ss_income / salary + 0.45)'}
  _b0: {uniform: [0.98, 1.15]}
  _bal: {expr: '_b0 * (1 + 0.06 * max(0, 65 - _ret_age))'}
  _pre_sh: {uniform: [0.65, 0.85]}
  _save: {uniform: [0.175, 0.205]}
  _spouse_gap: {uniform_int: [0, 4]}
  _two: {choice: [0, 1], weights: [0.3, 0.7]}
  _sh: {uniform: [0.2, 0.5]}
  _pia1: {expr: '(0.9 * min((_career * salary * (1 - spouse_salary_share) / 12), 1286) + 0.32 * max(0, min((_career * salary * (1 - spouse_salary_share) / 12), 7749) - 1286) + 0.15 * max(0, min((_career
      * salary * (1 - spouse_salary_share) / 12), 15375) - 7749))'}
  _pia2: {expr: '(0.9 * min((_career * salary * spouse_salary_share / 12), 1286) + 0.32 * max(0, min((_career * salary * spouse_salary_share / 12), 7749) - 1286) + 0.15 * max(0, min((_career * salary *
      spouse_salary_share / 12), 15375) - 7749))'}
  _spf: {expr: '1 - max(0, 67 - ss_age) * 12 * 25 / 3600'}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {expr: 2026 - _age}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {expr: 'max(65.25 if _ret_age <= 62 else 66.0, _ret_age + 1.0) + _claim_frac'}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 4]}
  salary: {uniform: [120000, 300000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {expr: _two * _sh}
  ss_income: {expr: '12 * ((_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2) * _spf)'}
  expenses: {expr: _spend * salary - health_expenses}
  health_expenses: {uniform: [36000, 52000]}
  balance_pre: {expr: _pre_sh * _bal * multiple_target(age(2026)) * salary}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: 'max((_save - match_percent) * salary - contribution_hsa - contribution_roth, min(pretax_limit(2026), salary - contribution_hsa + 0.02 * balance_taxable - 223000))'}
  balance_roth: {fixed: 0}
  contribution_roth: {expr: 'max(0, (_save - match_percent) * salary - contribution_hsa - pretax_limit(2026))'}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false]}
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
- spending_ratio() <= 1.0
- (expenses + 16000) / salary <= 0.79 or (expenses + 16000 - ss_income) / salary <= 0.44
- savings_rate() >= 0.15
- balance_ratio() >= 0.8
- bridge_years() <= 2
- retirement_age() >= 55
- valley_years() <= 2
- contribution_pre >= 0
- contribution_pre <= pretax_limit(2026)
- contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))
- retirement_year >= 2026 and retirement_year <= 2031
- magi_2026() <= 225000
```

```yaml
plan_id_pattern: ES-2-PM-H-{seed}
record_version: 0.1.0
scenarios:
- {id: elevated_spending, role: primary, expected: present, strength: marginal}
- {id: median_shortfall, role: secondary, expected: present, strength: marginal}
- {id: shortfall_risk, role: secondary, expected: present}
opportunities:
- scenario: elevated_spending
  action: reduce_spending
  years:
  - retirement_year + 1
  - planning_year
  size_per_year: [5000, 21000]
  note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
interactions: []
difficulty: 2
traps: []
expected_verdict: marginal
```
