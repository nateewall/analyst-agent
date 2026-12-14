```yaml
- Built from the RP P1 dials in references/claims.md, then the P4 settings.
- 'P4: flipped to married.'
```

```yaml
permutation: RP-4
claim: roth_phaseout
persona: high_earner_single (flipped to married)
as_of: 2026-01
record_version: 0.1.0
helpers:
  _ret_age: {uniform_int: [64, 65]}
  _hsa_on: {choice: [0, 1]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {expr: birth_year + _ret_age}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1978, 1990]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {uniform: [66.0, 67.0]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [255000, 285000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {uniform: [0.3, 0.5]}
  ss_income: {uniform: [32000, 45000]}
  expenses: {uniform: [70000, 110000]}
  health_expenses: {uniform: [8000, 12000]}
  balance_pre: {uniform: [100000, 600000]}
  basis_balance: {fixed: 0}
  contribution_pre: {expr: household_deferral_limit(2026) - contribution_roth}
  balance_roth: {uniform: [20000, 200000]}
  contribution_roth: {uniform: [10000, 24000]}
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
- magi_2026() >= 235000
- magi_2026() <= 240000
- valley_years() <= 2
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: RP-4-{seed}
record_version: 0.1.0
scenarios:
- id: roth_phaseout
  role: primary
  expected: present
  strength: clear
  note: household flip; thresholds rescaled, confirm with checker
opportunities:
- {scenario: roth_phaseout, action: backdoor_roth, years: [2026, retirement_year], size_per_year: [15000, 15000]}
interactions: []
difficulty: 2
traps: []
expected_verdict: accepted
```
