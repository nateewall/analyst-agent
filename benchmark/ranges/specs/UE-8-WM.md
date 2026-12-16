```yaml
- Built from the UE WM P1 dials in references/shortfall.md, then the P8 settings.
- 'P8: balance_taxable is missing; its P1 range is drawn as the helper _balance_taxable so the hidden household keeps the claim.'
```

```yaml
permutation: UE-8-WM
claim: underfunded_early_retirement
persona: working_couple
as_of: 2026-01
record_version: 0.1.0
helpers:
  _age: {uniform_int: [45, 52]}
  _ret_age: {uniform_int: [50, 54]}
  _ss_off: {uniform: [0.0, 0.9]}
  _spouse_gap: {uniform_int: [0, 4]}
  _cb: {uniform: [0.78, 0.95]}
  _career: {expr: '_cb * min(1, (_ret_age - 20) / 35)'}
  _career2: {expr: '_cb * min(1, (_ret_age - _spouse_gap - 20) / 35)'}
  _aime1: {expr: 'min(salary * (1 - spouse_salary_share) * _career / 12, 15375)'}
  _aime2: {expr: 'min(salary * spouse_salary_share * _career2 / 12, 15375)'}
  _pia1: {expr: '12 * (0.9 * min(_aime1, 1286) + 0.32 * max(0, min(_aime1, 7749) - 1286) + 0.15 * max(0, _aime1 - 7749))'}
  _pia2: {expr: '12 * (0.9 * min(_aime2, 1286) + 0.32 * max(0, min(_aime2, 7749) - 1286) + 0.15 * max(0, _aime2 - 7749))'}
  _spend: {uniform: [0.5, 0.66]}
  _sr: {uniform: [0.16, 0.22]}
  _tax_yrs: {uniform: [0.0, 0.6]}
  _roth_sh: {uniform: [0.0, 0.3]}
  _hsa_on: {choice: [0, 1]}
  _hsa_bal: {uniform: [2000, 15000]}
  _q: {uniform: [0.35, 0.85]}
  _g: {expr: 1.0270 if target_asset_mix == 3 else (1.0287 if target_asset_mix == 4 else (1.0301 if target_asset_mix == 5 else 1.0313))}
  _v: {expr: 1 / _g}
  _nw: {expr: _ret_age - _age + 1}
  _k: {expr: 55 - _ret_age}
  _npen: {expr: 59 - _ret_age}
  _nb: {expr: 66 - _ret_age}
  _sn: {expr: _g * (_g ** _nw - 1) / (_g - 1)}
  _S: {expr: expenses + health_expenses}
  _dpen: {expr: 'max((_S - 3220) / 0.8, (_S - 4360) / 0.78, (_S - 17660) / 0.68, (_S - 22532) / 0.66)'}
  _dmid: {expr: 'max((_S - 3220) / 0.9, (_S - 4360) / 0.88, (_S - 17660) / 0.78, (_S - 22532) / 0.76)'}
  _dpost: {expr: 'max(_S - ss_income, (_S - 0.915 * ss_income - 3550) / 0.9, (_S - 0.898 * ss_income - 4756) / 0.88, (_S - 0.813 * ss_income - 18386) / 0.78)'}
  _kpen: {expr: _dpen / _S}
  _kpost: {expr: '_dpost / max(1, _S - ss_income)'}
  _pv: {expr: (_dpen * (1 - _v ** _npen) + _dmid * (1 - _v ** 7) * _v ** _npen + _dpost * (1 - _v ** 29) * _v ** _nb + 1.1 * spouse_salary_share * ss_income * (1 - _v ** _spouse_gap) * _v ** _nb) / (1 -
      _v)}
  _C: {expr: contribution_pre + match_percent * salary + contribution_hsa}
  _F: {expr: ((_dpen + _C) * (1 - _v ** _k) + (_dpen - _dmid) * (1 - _v ** 4) * _v ** _k) / (1 - _v)}
  _Gub: {expr: _dpost * (1 - _v ** 20) * _v ** (75 - _ret_age) / (1 - _v)}
  _G: {expr: '_q * min(_F, _Gub)'}
  _other_f: {expr: _balance_taxable * _g ** _nw * _kpen + (balance_roth * _g ** _nw + balance_hsa * _g ** _nw + contribution_hsa * _sn) * _kpost + (contribution_pre + match_percent * salary) * _sn}
  _balance_taxable: {expr: _tax_yrs * (expenses + health_expenses)}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {expr: 2026 - _age}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {expr: 67.0 + _ss_off}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [100000, 250000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {uniform: [0.3, 0.5]}
  ss_income: {expr: '(_pia1 + _pia2) * claim_factor(ss_age) + max(0, 0.5 * _pia1 - _pia2)'}
  expenses: {expr: _spend * salary - health_expenses}
  health_expenses: {uniform: [12000, 20000]}
  balance_pre: {expr: (_pv - _G - _other_f) / _g ** _nw}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: 'min(pretax_limit(2026), max(match_percent * salary, (_sr - match_percent) * salary - contribution_hsa))'}
  balance_roth: {expr: _roth_sh * salary}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {fixed: 0}
  match_percent: {uniform: [0.02, 0.05]}
  balance_hsa: {expr: _hsa_on * _hsa_bal}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {missing: true}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- retirement_year >= 2026
- retirement_age() < 55
- savings_rate() >= 0.15
- balance_ratio() >= 0.80
- spending_ratio() <= 0.78
- valley_years() <= 2
- magi_2026() <= 222000
- balance_ratio() <= 1.8
- ss_income >= 0.30 * salary
```

```yaml
plan_id_pattern: UE-8-WM-{seed}
record_version: 0.1.0
scenarios:
- {id: underfunded_early_retirement, role: primary, expected: present, strength: clear}
- {id: median_shortfall, role: secondary, expected: present}
- {id: shortfall_risk, role: secondary, expected: present}
- {id: early_access, role: secondary, expected: present, note: every UE record pays the pre-59.5 penalty}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 74% of light-checker draws}
opportunities: []
interactions: []
difficulty: 3
traps: []
expected_verdict: needs_data
```
