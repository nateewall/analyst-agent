```yaml
- Built from the LB PS P1 dials in references/shortfall.md, then the P1 settings.
```

```yaml
permutation: LB-1-PS
claim: low_balance
persona: pre_retiree_single
as_of: 2026-01
record_version: 0.1.0
helpers:
  _age: {uniform_int: [59, 63]}
  _yl: {uniform_int: [0, 5]}
  _ret_age: {expr: 'min(67, max(64, _age + _yl))'}
  _ss_off: {uniform: [0.0, 0.9]}
  _career: {uniform: [0.8, 0.95]}
  _aime: {expr: 'min(salary * _career / 12, 15375)'}
  _pia: {expr: '12 * (0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749))'}
  _need: {uniform: [0.23, 0.34]}
  _sr: {uniform: [0.165, 0.2]}
  _bal: {uniform: [0.35, 0.62]}
  _tax_sh: {uniform: [0.05, 0.15]}
  _hsa_on: {choice: [0, 1]}
  _hsa_bal: {uniform: [0.0, 0.03]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {expr: 2026 - _age}
  spouse_birth_year: {fixed: null}
  ss_age: {expr: 'max(66.0, _ret_age + 1 + _ss_off)'}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [70000, 180000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {expr: _pia * claim_factor(ss_age)}
  expenses: {expr: _need * salary + ss_income - health_expenses}
  health_expenses: {uniform: [7000, 12000]}
  balance_pre: {expr: _bal * multiple_target(_age) * salary - balance_roth - balance_taxable - balance_hsa}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: 'min(pretax_limit(2026), max(0, (_sr - match_percent) * salary - contribution_hsa))'}
  balance_roth: {fixed: 0}
  contribution_roth: {expr: 'max(0, (_sr - match_percent) * salary - contribution_hsa) - contribution_pre'}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {fixed: false}
  profit_share_percent: {fixed: 0}
  match_percent: {uniform: [0.03, 0.05]}
  balance_hsa: {expr: _hsa_on * _hsa_bal * _bal * multiple_target(_age) * salary}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {expr: _tax_sh * _bal * multiple_target(_age) * salary}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- balance_ratio() <= 0.62
- savings_rate() >= 0.165
- spending_ratio() <= 0.76
- bridge_years() <= 1
- retirement_year <= 2031
- retirement_age() >= 55
- valley_years() <= 2
- contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))
- magi_2026() <= 133000
- guaranteed_coverage() >= 0.50
- median_depletion_year() >= birth_year + 88
- median_depletion_year() <= birth_year + 94
```

```yaml
plan_id_pattern: LB-1-PS-{seed}
record_version: 0.1.0
scenarios:
- {id: low_balance, role: primary, expected: present, strength: clear}
- {id: median_shortfall, role: secondary, expected: present}
- {id: shortfall_risk, role: secondary, expected: present}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 78% of light-checker draws}
opportunities:
- {scenario: low_balance, action: delay_retirement, years: [retirement_year + 1, retirement_year + 2], note: work two more years; saving 5% more halves only about a quarter to a half of these shortfalls}
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
