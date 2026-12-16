```yaml
- Built from the ES PS P1 dials in references/shortfall.md, then the P7 settings.
- 'P7: composite with UB from references/shortfall.md.'
```

```yaml
permutation: ES-7-PS
claim: elevated_spending
persona: pre_retiree_single
as_of: 2026-01
record_version: 0.1.0
helpers:
  _age: {uniform_int: [55, 57]}
  _hsa_on: {choice: [0, 1]}
  _career: {uniform: [0.85, 1.0]}
  _spend: {expr: expenses + health_expenses}
  _save: {uniform: [0.22, 0.27]}
  _pia1: {expr: '0.9 * min(_aime, 1286) + 0.32 * max(0, min(_aime, 7749) - 1286) + 0.15 * max(0, _aime - 7749)'}
  _ret_in: {choice: [0, 1], weights: [0.7, 0.3]}
  _aime: {expr: 'min(_career * salary / 12, 15375)'}
  _need: {uniform: [0.455, 0.475]}
  _roth_c: {uniform: [0.0, 0.3]}
  _k: {uniform: [2.5, 2.85]}
  _kk: {expr: _k - 0.3 * (_L - 13)}
  _tax_sh: {uniform: [0.04, 0.12]}
  _roth_sh: {uniform: [0.06, 0.12]}
  _g: {expr: 0.0313 + 0.0012 * (target_asset_mix - 6)}
  _W: {expr: retirement_year - 2025}
  _L: {expr: bridge_years()}
  _ti1: {expr: 1.12 * _spend - 16100}
  _D1: {expr: '_spend + (0.10 * min(max(_ti1, 0), 12400) + 0.12 * max(0, min(_ti1, 50400) - 12400) + 0.22 * max(0, min(_ti1, 105700) - 50400) + 0.24 * max(0, _ti1 - 105700))'}
  _ti2: {expr: 1.2 * (_spend - ss_income) + 0.85 * ss_income - 18150}
  _D2: {expr: '_spend - ss_income + (0.10 * min(max(_ti2, 0), 12400) + 0.12 * max(0, min(_ti2, 50400) - 12400) + 0.22 * max(0, min(_ti2, 105700) - 50400) + 0.24 * max(0, _ti2 - 105700))'}
  _P: {expr: _D1 * (1 - (1 + _g) ** (-_L)) / (1 - 1 / (1 + _g)) + _D2 * (1 - (1 + _g) ** (-_kk)) / (1 - 1 / (1 + _g)) * (1 + _g) ** (-_L)}
  _B0: {expr: 'max(0, (_P - _save * salary * (1 + _g) * ((1 + _g) ** _W - 1) / _g) / (1 + _g) ** _W)'}
fields:
  retirement_year: {expr: 2026 + _ret_in}
  planning_year: {expr: birth_year + 95}
  birth_year: {expr: 2026 - _age}
  spouse_birth_year: {fixed: null}
  ss_age: {fixed: 70.0}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [5, 6]}
  salary: {uniform: [70000, 90000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {expr: 12 * _pia1 * claim_factor(ss_age)}
  expenses: {expr: ss_income + _need * salary - health_expenses}
  health_expenses: {uniform: [7000, 12000]}
  balance_pre: {expr: (1 - _tax_sh - _roth_sh) * _B0 - balance_hsa}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: (_save - match_percent) * salary - contribution_hsa - contribution_roth}
  balance_roth: {expr: _roth_sh * _B0}
  contribution_roth: {expr: _roth_c * ((_save - match_percent) * salary - contribution_hsa)}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {fixed: 0}
  match_percent: {uniform: [0.03, 0.05]}
  balance_hsa: {expr: _hsa_on * 0.02 * _B0}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {expr: _tax_sh * _B0}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- spending_ratio() > 0.80
- savings_need_ratio() > 0.45
- savings_rate() >= 0.15
- retirement_age() >= 55
- valley_years() <= 2
- contribution_pre >= 0
- contribution_pre <= pretax_limit(2026)
- contribution_pre + contribution_roth <= min(household_deferral_limit(2026), household_deferral_limit(retirement_year))
- bridge_years() >= 12
- balance_ratio() >= 0.80
- guaranteed_coverage() >= 0.51
- magi_2026() <= 113000
- spending_ratio() <= 1.0
- ss_income / claim_factor(ss_age) <= 0.45 * salary
- ss_income / claim_factor(ss_age) >= 0.30 * salary
- abs(rmd_year_magi() - 109000) >= 10000
- min(abs(est_magi(birth_year + 63) - 109000), abs(est_magi(birth_year + 64) - 109000), abs(est_magi(birth_year + 65) - 109000), abs(est_magi(birth_year + 66) - 109000), abs(est_magi(birth_year + 67) -
  109000), abs(est_magi(birth_year + 68) - 109000), abs(est_magi(birth_year + 69) - 109000), abs(est_magi(birth_year + 70) - 109000), abs(est_magi(birth_year + 71) - 109000), abs(est_magi(birth_year + 72)
  - 109000), abs(est_magi(birth_year + 73) - 109000), abs(est_magi(birth_year + 74) - 109000), abs(est_magi(birth_year + 75) - 109000), abs(est_magi(birth_year + 76) - 109000), abs(est_magi(birth_year +
  77) - 109000), abs(est_magi(birth_year + 78) - 109000), abs(est_magi(birth_year + 79) - 109000), abs(est_magi(birth_year + 80) - 109000), abs(est_magi(birth_year + 81) - 109000), abs(est_magi(birth_year
  + 82) - 109000), abs(est_magi(birth_year + 83) - 109000), abs(est_magi(birth_year + 84) - 109000), abs(est_magi(birth_year + 85) - 109000), abs(est_magi(birth_year + 86) - 109000), abs(est_magi(birth_year
  + 87) - 109000), abs(est_magi(birth_year + 88) - 109000), abs(est_magi(birth_year + 89) - 109000), abs(est_magi(birth_year + 90) - 109000), abs(est_magi(birth_year + 91) - 109000), abs(est_magi(birth_year
  + 92) - 109000), abs(est_magi(birth_year + 93) - 109000), abs(est_magi(birth_year + 94) - 109000), abs(est_magi(birth_year + 95) - 109000)) >= 10000
```

```yaml
plan_id_pattern: ES-7-PS-{seed}
record_version: 0.1.0
scenarios:
- {id: elevated_spending, role: primary, expected: present, strength: clear}
- {id: underfunded_bridge, role: primary, expected: present, strength: clear}
- {id: median_shortfall, role: secondary, expected: present}
- {id: shortfall_risk, role: secondary, expected: present}
opportunities:
- scenario: elevated_spending
  action: reduce_spending
  years:
  - retirement_year + 1
  - planning_year
  size_per_year: [12000, 15000]
  note: to 80% of salary, or to Social Security plus 45% of salary if that is lower
- {scenario: underfunded_bridge, action: delay_retirement, years: [retirement_year + 1, retirement_year + 3], note: up to three years; claiming at retirement instead makes the shortfall worse}
interactions:
- {a: elevated_spending, b: underfunded_bridge, type: reinforcing}
difficulty: 2
traps: []
expected_verdict: accepted
```
