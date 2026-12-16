```yaml
- Built from the LS WS P1 dials in references/shortfall.md, then the P7 settings.
- 'P7: composite with LB from references/shortfall.md.'
```

```yaml
permutation: LS-7-WS
claim: low_savings_rate
persona: working_single
as_of: 2026-01
record_version: 0.1.0
helpers:
  _age: {uniform_int: [35, 50]}
  _ret_age: {uniform_int: [65, 67]}
  _ss_off: {uniform: [0.0, 0.9]}
  _career: {uniform: [0.78, 0.95]}
  _aime: {expr: 'min(salary * _career / 12, 15375)'}
  _pia: {expr: '12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))'}
  _spend: {uniform: [0.66, 0.76]}
  _sr: {uniform: [0.06, 0.1]}
  _bal: {uniform: [0.5, 0.72]}
  _tax_sh: {uniform: [0.05, 0.15]}
  _roth_sh: {uniform: [0.0, 0.015]}
  _hsa_on: {choice: [0, 1]}
  _hsa_bal: {uniform: [2000, 15000]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {expr: 2026 - _age}
  spouse_birth_year: {fixed: null}
  ss_age: {expr: 'max(66.0, _ret_age + 1 + _ss_off)'}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [4, 5]}
  salary: {uniform: [80000, 150000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {expr: _pia * claim_factor(ss_age)}
  expenses: {expr: _spend * salary - health_expenses}
  health_expenses: {uniform: [7000, 11000]}
  balance_pre: {expr: _bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: 'max(match_percent * salary, (_sr - match_percent) * salary - contribution_hsa)'}
  balance_roth: {expr: _roth_sh * _bal * multiple_target(_age) * salary}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {fixed: false}
  profit_share_percent: {fixed: 0}
  match_percent: {uniform: [0.02, 0.035]}
  balance_hsa: {expr: _hsa_on * _hsa_bal}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {expr: _tax_sh * _bal * multiple_target(_age) * salary}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- savings_rate() < 0.15
- spending_ratio() <= 0.78
- bridge_years() <= 1
- retirement_age() >= 55
- valley_years() <= 2
- magi_2026() <= 133000
- savings_rate() <= 0.10
- balance_ratio() < 0.75
- guaranteed_coverage() <= 0.55
- median_depletion_year() >= birth_year + 88
- median_depletion_year() <= birth_year + 92
```

```yaml
plan_id_pattern: LS-7-WS-{seed}
record_version: 0.1.0
scenarios:
- {id: low_savings_rate, role: primary, expected: present, strength: clear}
- {id: low_balance, role: primary, expected: present, strength: clear}
- {id: median_shortfall, role: secondary, expected: present}
- {id: shortfall_risk, role: secondary, expected: present}
opportunities:
- scenario: low_savings_rate
  action: raise_savings
  years: [2026, retirement_year]
  size_per_year: [6000, 9000]
  note: to a 15% savings rate, employer money included
- {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years}
interactions:
- {a: low_savings_rate, b: low_balance, type: reinforcing}
difficulty: 2
traps: []
expected_verdict: accepted
```
