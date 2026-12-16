```yaml
- Built from the UE WS P1 dials in references/shortfall.md, then the P7 settings.
- 'P7: composite with LS from references/shortfall.md.'
```

```yaml
permutation: UE-7-WS
claim: underfunded_early_retirement
persona: working_single
as_of: 2026-01
record_version: 0.1.0
helpers:
  _age: {uniform_int: [45, 52]}
  _ret_age: {uniform_int: [51, 54]}
  _ss_off: {uniform: [0.0, 0.9]}
  _career: {uniform: [0.75, 0.92]}
  _aime: {expr: 'min(salary * _career / 12, 15375)'}
  _pia: {expr: '12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))'}
  _spend: {uniform: [0.42, 0.58]}
  _sr: {uniform: [0.09, 0.125]}
  _tax_yrs: {uniform: [0.0, 0.6]}
  _hsa_on: {choice: [0, 1]}
  _hsa_bal: {uniform: [2000, 15000]}
  _q: {uniform: [0.5, 1.45]}
  _g: {expr: 1.0270 if target_asset_mix == 3 else (1.0287 if target_asset_mix == 4 else (1.0301 if target_asset_mix == 5 else 1.0313))}
  _nw: {expr: _ret_age - _age + 1}
  _npen: {expr: 59 - _ret_age}
  _nb: {expr: 66 - _ret_age}
  _sn: {expr: _g * (_g ** _nw - 1) / (_g - 1)}
  _S: {expr: expenses + health_expenses}
  _dpen: {expr: 'max((_S - 2180) / 0.78, (_S - 8830) / 0.68, (_S - 11266) / 0.66)'}
  _dmid: {expr: 'max((_S - 2180) / 0.88, (_S - 8830) / 0.78, (_S - 11266) / 0.76)'}
  _dpost: {expr: 'max(0, _S - ss_income + 0.10 * min(_t3, 12400) + 0.12 * max(0, min(_t3, 50400) - 12400) + 0.22 * max(0, min(_t3, 105700) - 50400) + 0.24 * max(0, _t3 - 105700))'}
  _kpen: {expr: _dpen / _S}
  _kpost: {expr: '_dpost / max(1, _S - ss_income)'}
  _pv: {expr: (_dpen * (1 - _g ** (-_npen)) + _dmid * (1 - _g ** (-7)) * _g ** (-_npen) + _dpost * (1 - _g ** (-29)) * _g ** (-_nb)) / (1 - 1 / _g)}
  _other_f: {expr: balance_taxable * _g ** _nw * _kpen + (balance_roth * _g ** _nw + balance_hsa * _g ** _nw + contribution_hsa * _sn) * _kpost + (contribution_pre + match_percent * salary) * _sn}
  _dfl: {expr: 1.025 ** (2026 - birth_year - 77)}
  _d0: {expr: 'max(0, _S - ss_income)'}
  _t1: {expr: 'max(0, _d0 + min(0.85 * ss_income, 0.85 * max(0, _d0 + 0.5 * ss_income - 34000 * _dfl) + min(0.5 * ss_income, 0.5 * max(0, min(_d0 + 0.5 * ss_income, 34000 * _dfl) - 25000 * _dfl))) - 18150)'}
  _d1: {expr: 'max(0, _S - ss_income + 0.10 * min(_t1, 12400) + 0.12 * max(0, min(_t1, 50400) - 12400) + 0.22 * max(0, min(_t1, 105700) - 50400) + 0.24 * max(0, _t1 - 105700))'}
  _t2: {expr: 'max(0, _d1 + min(0.85 * ss_income, 0.85 * max(0, _d1 + 0.5 * ss_income - 34000 * _dfl) + min(0.5 * ss_income, 0.5 * max(0, min(_d1 + 0.5 * ss_income, 34000 * _dfl) - 25000 * _dfl))) - 18150)'}
  _d2: {expr: 'max(0, _S - ss_income + 0.10 * min(_t2, 12400) + 0.12 * max(0, min(_t2, 50400) - 12400) + 0.22 * max(0, min(_t2, 105700) - 50400) + 0.24 * max(0, _t2 - 105700))'}
  _t3: {expr: 'max(0, _d2 + min(0.85 * ss_income, 0.85 * max(0, _d2 + 0.5 * ss_income - 34000 * _dfl) + min(0.5 * ss_income, 0.5 * max(0, min(_d2 + 0.5 * ss_income, 34000 * _dfl) - 25000 * _dfl))) - 18150)'}
  _pv77: {expr: (_dpen * (1 - _g ** (-_npen)) + _dmid * (1 - _g ** (-7)) * _g ** (-_npen) + _dpost * (1 - _g ** (-11)) * _g ** (-_nb)) / (1 - 1 / _g)}
  _leff: {expr: 'max(0, 0.15 - savings_rate()) * salary * _sn * _kpen'}
  _gap: {expr: _q * _leff + 0.03 * _S}
  _H: {expr: (_g ** (_age - 25) - 1) / (_g - 1)}
  _rho: {expr: 'salary_multiple() / _H / max(0.01, savings_rate())'}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {expr: 2026 - _age}
  spouse_birth_year: {fixed: null}
  ss_age: {expr: 67.0 + _ss_off}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [70000, 150000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {expr: _pia * claim_factor(ss_age)}
  expenses: {expr: _spend * salary - health_expenses}
  health_expenses: {uniform: [7000, 11000]}
  balance_pre: {expr: (_pv - _gap - _other_f) / _g ** _nw}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: 'max(match_percent * salary, (_sr - match_percent) * salary - contribution_hsa)'}
  balance_roth: {fixed: 0}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {fixed: false}
  profit_share_percent: {fixed: 0}
  match_percent: {uniform: [0.01, 0.03]}
  balance_hsa: {expr: _hsa_on * _hsa_bal}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {expr: _tax_yrs * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- retirement_year >= 2026
- retirement_age() < 55
- balance_ratio() >= 0.80
- spending_ratio() <= 0.78
- valley_years() <= 2
- magi_2026() <= 133000
- retirement_year - 2025 >= 3
- savings_rate() < 0.15
- balance_pre >= 20000
- _rho >= 1.0
- _rho <= 1.8
- expenses >= 30000
- ss_income / claim_factor(ss_age) >= 0.30 * salary
- _pv - _gap >= 1.03 * _pv77
- median_depletion_year() > claim_year() + 5
```

```yaml
plan_id_pattern: UE-7-WS-{seed}
record_version: 0.1.0
scenarios:
- {id: underfunded_early_retirement, role: primary, expected: present, strength: clear}
- {id: low_savings_rate, role: primary, expected: present, strength: clear}
- {id: median_shortfall, role: secondary, expected: present}
- {id: shortfall_risk, role: secondary, expected: present}
- {id: early_access, role: secondary, expected: present, note: every UE record pays the pre-59.5 penalty}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 94% of light-checker draws}
opportunities:
- {scenario: underfunded_early_retirement, action: delay_retirement, years: [retirement_year + 1, birth_year + 55], note: 'work to 55, when the Rule of 55 lets the 401(k) pay out without the penalty'}
- scenario: low_savings_rate
  action: raise_savings
  years: [2026, retirement_year]
  size_per_year: [3000, 6000]
  note: to a 15% savings rate, employer money included
interactions:
- {a: underfunded_early_retirement, b: low_savings_rate, type: reinforcing}
difficulty: 2
traps: []
expected_verdict: accepted
```
