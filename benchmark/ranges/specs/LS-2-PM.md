```yaml
- Built from the LS PM P1 dials in references/shortfall.md, then the P2 settings.
```

```yaml
permutation: LS-2-PM
claim: low_savings_rate
persona: pre_retiree
as_of: 2026-01
record_version: 0.1.0
helpers:
  _age: {uniform_int: [59, 62]}
  _yl: {fixed: 5}
  _spouse_gap: {uniform_int: [0, 2]}
  _ret_age: {expr: 'min(67, max(64, _age + _yl))'}
  _ss_off: {uniform: [0.5, 1.9]}
  _career: {uniform: [0.8, 0.95]}
  _aime1: {expr: 'min(salary * (1 - spouse_salary_share) * _career / 12, 15375)'}
  _aime2: {expr: 'min(salary * spouse_salary_share * _career / 12, 15375)'}
  _pia1: {expr: '12 * (0.9 * min(_aime1, 1286) + 0.32 * max(0, min(_aime1, 7749) - 1286) + 0.15 * max(0, _aime1 - 7749))'}
  _pia2: {expr: '12 * (0.9 * min(_aime2, 1286) + 0.32 * max(0, min(_aime2, 7749) - 1286) + 0.15 * max(0, _aime2 - 7749))'}
  _spm: {expr: 'max(0, (67 - ss_age) * 12)'}
  _spf: {expr: '1.0 if ss_age >= 67 else 1 - (25 / 3600) * min(36, _spm) - (5 / 1200) * max(0, _spm - 36)'}
  _one: {choice: [1, 0], weights: [0.3, 0.7]}
  _sh: {uniform: [0.15, 0.5]}
  _w: {uniform: [0.05, 0.065]}
  _spend: {expr: ss_income / salary + _w * _bal * multiple_target(_age)}
  _sr: {uniform: [0.075, 0.105]}
  _bal: {uniform: [0.6, 0.72]}
  _tax_sh: {uniform: [0.05, 0.15]}
  _roth_sh: {uniform: [0.0, 0.02]}
  _hsa_on: {choice: [0, 1]}
  _hsa_bal: {uniform: [3000, 20000]}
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
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {expr: 'max(66.0, _ret_age + 1 + _ss_off)'}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 5]}
  salary: {uniform: [120000, 235000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {expr: 0.0 if _one == 1 else _sh}
  ss_income: {expr: '(_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2) * _spf'}
  expenses: {expr: _spend * salary - health_expenses}
  health_expenses: {uniform: [12000, 20000]}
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
- balance_ratio() < 0.75
- spending_ratio() <= 0.76
- savings_need_ratio() <= 0.42
- bridge_years() <= 1
- retirement_age() >= 55
- valley_years() <= 2
- retirement_year >= 2026 and retirement_year <= 2031
- contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))
- magi_2026() <= 222000
- median_depletion_year() >= birth_year + 90 and median_depletion_year() <= birth_year + 94
```

```yaml
plan_id_pattern: LS-2-PM-{seed}
record_version: 0.1.0
scenarios:
- {id: low_savings_rate, role: primary, expected: present, strength: marginal}
- {id: median_shortfall, role: secondary, expected: present}
- {id: shortfall_risk, role: secondary, expected: present}
- {id: low_balance, role: secondary, expected: present}
opportunities:
- scenario: low_savings_rate
  action: raise_savings
  years: [2026, retirement_year]
  size_per_year: [8000, 14000]
  note: to a 15% savings rate, employer money included
- {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years}
interactions:
- {a: low_savings_rate, b: low_balance, type: reinforcing}
difficulty: 2
traps: []
expected_verdict: marginal
```
