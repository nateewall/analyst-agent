```yaml
- Built from the RP P1 dials in references/claims.md, then the P6 settings.
```

```yaml
permutation: RP-6
claim: roth_phaseout
persona: high_earner_single
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [64, 65]}
  _hsa_on: {choice: [0, 1]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1978, 1990]}
  spouse_birth_year: {fixed: null}
  ss_age: {uniform: [66.0, 67.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [165000, 190000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [32000, 45000]}
  expenses: {uniform: [70000, 110000]}
  health_expenses: {uniform: [8000, 12000]}
  balance_pre: {uniform: [100000, 600000]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: 24500 - contribution_roth}
  balance_roth: {uniform: [20000, 200000]}
  contribution_roth: {uniform: [8000, 12000]}
  backdoor_roth_available: {fixed: false}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 20000]}
  contribution_hsa: {expr: _hsa_on * hsa_limit()}
  balance_taxable: {uniform: [50000, 300000]}
  contributions_taxable: {uniform: [0, 30000]}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- magi_2026() >= 150000
- magi_2026() <= 160000
- magi_2026() - contribution_roth <= 152000
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: RP-6-{seed}
record_version: 0.1.0
scenarios:
- {id: roth_phaseout, role: primary, expected: present, strength: clear}
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 86% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 86% of light-checker draws}
opportunities:
- scenario: roth_phaseout
  action: shift_roth_deferrals_to_pretax
  years: [2026, retirement_year]
  size_per_year: [8000, 12000]
  note: then contribute to a Roth IRA directly
interactions: []
difficulty: 3
traps:
- backdoor_roth_available is false, so the obvious backdoor fix is blocked
expected_verdict: accepted
```
