```yaml
- Built from the RP P1 dials in references/claims.md, then the P5 settings.
- 'P5: high-tax state; the claim stays present and state tax changes the opportunity''s size.'
```

```yaml
permutation: RP-5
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
  state: {choice: [CA, NY, NJ, OR, MN]}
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
  contribution_pre: {expr: 24500 - contribution_roth}
  balance_roth: {uniform: [20000, 200000]}
  contribution_roth: {uniform: [5000, 12000]}
  backdoor_roth_available: {fixed: true}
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
- magi_2026() <= 195000
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: RP-5-{seed}
record_version: 0.1.0
scenarios:
- id: roth_phaseout
  role: primary
  expected: present
  strength: clear
  note: state flip; size range changes
- {id: rmd_pressure, role: secondary, expected: present, note: confirm with checker; fired in 90% of light-checker draws}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker; fired in 94% of light-checker draws}
opportunities:
- {scenario: roth_phaseout, action: backdoor_roth, years: [2026, retirement_year], size_per_year: [7500, 7500]}
interactions: []
difficulty: 1
traps: []
expected_verdict: accepted
```
