```yaml
- Built from the UB PS P1 dials in references/shortfall.md, then the P5 settings.
- 'P5: high-tax state; state tax deepens the shortfall, so the claim stays present and the fix sizes do not change.'
```

```yaml
permutation: UB-5-PS
claim: underfunded_bridge
persona: pre_retiree_single
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {choice: [56, 57, 58], weights: [0.4, 0.35, 0.25]}
  _u: {uniform: [0.0, 1.0]}
  _yl: {expr: 'min(3, _ret_age - 55, floor(_u * (min(3, _ret_age - 55) + 1)))'}
  _age: {expr: _ret_age - _yl}
  _career: {uniform: [0.85, 1.0]}
  _aime: {expr: 'min(_career * salary / 12, 15375)'}
  _pia: {expr: '12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))'}
  _bal: {uniform: [0.83, 0.93]}
  _fund_ref: {fixed: 0.86}
  _fund: {uniform: [0.86, 0.94]}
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
  spouse_birth_year: {fixed: null}
  ss_age: {choice: [69.0, 70.0], weights: [0.55, 0.45]}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 5]}
  salary: {uniform: [70000, 160000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {expr: _pia * claim_factor(ss_age)}
  expenses: {expr: _spend - health_expenses}
  health_expenses: {uniform: [7000, 12000]}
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
- magi_2026() <= 133000
- _cov_ref >= 0.67 and _cov_ref <= 0.78
```

```yaml
plan_id_pattern: UB-5-PS-{seed}
record_version: 0.1.0
scenarios:
- id: underfunded_bridge
  role: primary
  expected: present
  strength: clear
  note: state flip; state tax deepens the shortfall
- {id: median_shortfall, role: secondary, expected: present}
- {id: shortfall_risk, role: secondary, expected: present}
opportunities:
- {scenario: underfunded_bridge, action: delay_retirement, years: [retirement_year + 1, retirement_year + 3], note: up to three years; claiming at retirement instead makes the shortfall worse}
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
