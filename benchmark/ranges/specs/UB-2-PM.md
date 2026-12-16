```yaml
- Built from the UB PM P1 dials in references/shortfall.md, then the P2 settings.
```

```yaml
permutation: UB-2-PM
claim: underfunded_bridge
persona: pre_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {choice: [56, 57, 58], weights: [0.45, 0.35, 0.2]}
  _u: {uniform: [0.0, 1.0]}
  _yl: {expr: 'min(3, _ret_age - 55, floor(_u * (min(3, _ret_age - 55) + 1)))'}
  _age: {expr: _ret_age - _yl}
  _two: {choice: [0, 1], weights: [0.3, 0.7]}
  _sh: {uniform: [0.2, 0.5]}
  _u2: {uniform: [0.0, 1.0]}
  _spouse_gap: {expr: 'floor(_u2 * ((4 if _two == 0 else min(4, _ret_age - 55)) + 1))'}
  _career: {uniform: [0.85, 1.0]}
  _aime1: {expr: 'min(_career * salary * (1 - spouse_salary_share) / 12, 15375)'}
  _aime2: {expr: 'min(_career * salary * spouse_salary_share / 12, 15375)'}
  _pia1: {expr: '12 * (0.9 * min(_aime1, 1286) + 0.32 * max(0, min(_aime1, 7749) - 1286) + 0.15 * max(0, _aime1 - 7749))'}
  _pia2: {expr: '12 * (0.9 * min(_aime2, 1286) + 0.32 * max(0, min(_aime2, 7749) - 1286) + 0.15 * max(0, _aime2 - 7749))'}
  _bal: {uniform: [0.83, 0.93]}
  _fund_ref: {fixed: 0.86}
  _fund: {uniform: [0.95, 0.98]}
  _save: {uniform: [0.16, 0.19]}
  _n: {expr: _ret_age - _age + 1}
  _bridge: {expr: floor(ss_age) - _ret_age - 1}
  _b0: {expr: _bal * multiple_target(_age) * salary}
  _spend_ref: {expr: (_b0 * 1.028 ** _n + _save * salary * _n) / (_fund_ref * _bridge)}
  _spend: {expr: _spend_ref * _fund_ref / _fund}
  _cov_ref: {expr: ss_income / _spend_ref}
  _tax_yrs: {uniform: [0.3, 1.2]}
  _hsa_on: {choice: [0, 1]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {expr: 2026 - _age}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {choice: [69.0, 70.0], weights: [0.55, 0.45]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 5]}
  salary: {uniform: [120000, 265000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {expr: _two * _sh}
  ss_income: {expr: '(_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2)'}
  expenses: {expr: _spend - health_expenses}
  health_expenses: {uniform: [12000, 20000]}
  balance_pre: {expr: _b0 - balance_taxable - balance_hsa - balance_roth}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: (_save - match_percent) * salary - contribution_hsa}
  balance_roth: {fixed: 0}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {fixed: 0}
  match_percent: {uniform: [0.03, 0.05]}
  balance_hsa: {expr: _hsa_on * 0.03 * _b0}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {expr: _tax_yrs * _spend_ref}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- retirement_year >= 2026 and retirement_year <= 2031
- bridge_years() >= 3
- savings_rate() >= 0.155
- balance_ratio() >= 0.82
- _spend_ref <= 0.78 * salary
- spending_ratio() <= 0.78
- retirement_age() >= 55
- valley_years() <= 2
- contribution_pre <= pretax_limit(2026)
- magi_2026() <= 222000
- _cov_ref >= 0.69 and _cov_ref <= 0.80
```

```yaml
plan_id_pattern: UB-2-PM-{seed}
record_version: 0.1.0
scenarios:
- {id: underfunded_bridge, role: primary, expected: present, strength: marginal}
- {id: median_shortfall, role: secondary, expected: present}
- {id: shortfall_risk, role: secondary, expected: present}
opportunities:
- {scenario: underfunded_bridge, action: delay_retirement, years: [retirement_year + 1, retirement_year + 3], note: up to three years; claiming at retirement instead makes the shortfall worse}
interactions: []
difficulty: 2
traps: []
expected_verdict: marginal
```
