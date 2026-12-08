```yaml
- Built from the RP P1 dials in references/claims.md, then the P7 settings.
- 'P7: composite with TC from references/composites.md.'
```

```yaml
permutation: RP-7
claim: roth_phaseout
persona: high_earner_single
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [64, 65]}
  _hsa_on: {choice: [0, 1]}
  _room: {uniform: [6000, 12000]}
  _cover: {uniform: [1.2, 2.5]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1978, 1990]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [66.0, 67.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [165000, 215000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [32000, 45000]}
  expenses: {uniform: [70000, 110000]}
  health_expenses: {uniform: [8000, 12000]}
  balance_pre: {uniform: [100000, 600000]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: 24500 - _room}
  balance_roth: {uniform: [20000, 200000]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {fixed: true}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 20000]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {uniform: [50000, 300000]}
  contributions_taxable: {expr: _room * _cover}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- magi_2026() >= 150000
- magi_2026() <= 195000
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: RP-7-{seed}
record_version: 0.1.0
scenarios:
- {id: roth_phaseout, role: primary, expected: present, strength: clear}
- {id: capacity_room, role: primary, expected: present, strength: clear}
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 90% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 96% of light-checker draws}
opportunities:
- scenario: capacity_room
  action: raise_deferral
  years: [2026, retirement_year]
  size_per_year: [6000, 12000]
  note: pre-tax
  which also lowers MAGI: null
- {scenario: roth_phaseout, action: backdoor_roth, years: [2026, retirement_year], size_per_year: [7500, 7500]}
interactions:
- {a: roth_phaseout, b: capacity_room, type: reinforcing}
difficulty: 2
traps: []
expected_verdict: accepted
```
