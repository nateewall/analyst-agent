```yaml
- Built from the LS WS P1 dials in references/shortfall.md, then the P5 settings.
- 'P5: high-tax state; state tax deepens the shortfall, so the claim stays present and the fix sizes do not change.'
```

```yaml
permutation: LS-5-WS
claim: low_savings_rate
persona: working_single
as_of: 2026-01
record_version: 0.1.0
helpers:
  _band: {choice: [0, 1, 2, 3], weights: [0.1, 0.12, 0.19, 0.59]}
  _u: {uniform: [0.0, 1.0]}
  _age: {expr: 'min(50, 30 + 5 * _band + floor(_u * (6 if _band == 3 else 5)))'}
  _ret_age: {choice: [64, 65, 66, 67], weights: [0.09, 0.13, 0.3, 0.48]}
  _ss_off: {uniform: [0.0, 0.9]}
  _career: {uniform: [0.78, 0.95]}
  _aime: {expr: 'min(salary * _career / 12, 15375)'}
  _pia: {expr: '12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))'}
  _spend: {uniform: [0.72, 0.78]}
  _sr: {uniform: [0.03, 0.09]}
  _bal: {uniform: [0.8, 0.95]}
  _tax_sh: {uniform: [0.05, 0.15]}
  _roth_sh: {uniform: [0.0, 0.06]}
  _hsa_on: {choice: [0, 1]}
  _hsa_bal: {uniform: [2000, 15000]}
  _formula: {choice: [0, 1, 2]}
  _mrate: {expr: 1.0 if _formula < 2 else 0.5}
  _mlim: {expr: 0.03 if _formula == 0 else (0.04 if _formula == 1 else 0.06)}
  _hsa_r: {expr: hsa_limit() / salary if (_hsa_on == 1 and hsa_limit() <= 0.5 * _sr * salary) else 0.0}
  _r: {expr: _sr - _hsa_r}
  _d: {expr: _r / (1 + _mrate) if _r / (1 + _mrate) <= _mlim else _r - _mrate * _mlim}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {expr: 2026 - _age}
  spouse_birth_year: {fixed: null}
  ss_age: {expr: 'max(66.0, _ret_age + 1 + _ss_off)'}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 5]}
  salary: {uniform: [60000, 150000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {expr: _pia * claim_factor(ss_age)}
  expenses: {expr: _spend * salary - health_expenses}
  health_expenses: {uniform: [7000, 11000]}
  balance_pre: {expr: _bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: 'min(_d * salary, pretax_limit(2026), pretax_limit(retirement_year))'}
  balance_roth: {expr: _roth_sh * _bal * multiple_target(_age) * salary}
  contribution_roth: {expr: _d * salary - contribution_pre}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false]}
  profit_share_percent: {fixed: 0}
  match_percent: {expr: _r - _d}
  balance_hsa: {expr: _hsa_on * _hsa_bal}
  contribution_hsa: {expr: _hsa_r * salary}
  balance_taxable: {expr: _tax_sh * _bal * multiple_target(_age) * salary}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- savings_rate() < 0.15
- balance_ratio() >= 0.80
- spending_ratio() <= 0.78
- bridge_years() <= 1
- retirement_age() >= 55
- valley_years() <= 2
- contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))
- magi_2026() <= 133000
- median_depletion_year() <= birth_year + 90
```

```yaml
plan_id_pattern: LS-5-WS-{seed}
record_version: 0.1.0
scenarios:
- id: low_savings_rate
  role: primary
  expected: present
  strength: clear
  note: state flip; state tax deepens the shortfall
- {id: median_shortfall, role: secondary, expected: present}
- {id: shortfall_risk, role: secondary, expected: present}
opportunities:
- scenario: low_savings_rate
  action: raise_savings
  years: [2026, retirement_year]
  size_per_year: [7000, 14000]
  note: to a 15% savings rate, employer money included
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
