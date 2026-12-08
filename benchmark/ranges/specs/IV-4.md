```yaml
- Built from the IV P1 dials in references/claims.md, then the P4 settings.
- 'P4: flipped to single; money ranges scaled by 0.6.'
```

```yaml
permutation: IV-4
claim: income_valley
persona: newly_retired_couple (flipped to single)
as_of: 2026-01
record_version: 0.1.0
helpers:
  _runway: {uniform: [5.5, 8.0]}
fields:
  retirement_year: {uniform_int: [2024, 2025]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1964, 1966]}
  spouse_birth_year: {fixed: null}
  ss_age: {choice: [70, 69], weights: [0.8, 0.2]}
  state: {choice: [TX, FL, NV, WA, TN]}
  filing_status: {fixed: single}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [90000.0, 180000.0]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {fixed: 0}
  ss_income: {uniform: [33000.0, 60000.0]}
  expenses: {uniform: [45000.0, 72000.0]}
  health_expenses: {uniform: [6000.0, 14000.0]}
  balance_pre: {uniform: [720000.0, 1320000.0]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [0.0, 90000.0]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {fixed: 0}
  match_percent: {fixed: 0}
  balance_hsa: {uniform: [0.0, 18000.0]}
  contribution_hsa: {fixed: 0}
  balance_taxable: {expr: _runway * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- balance_pre / (balance_pre + balance_taxable + balance_roth) >= 0.55
- est_taxable_income(2026) <= 10400
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: IV-4-{seed}
record_version: 0.1.0
scenarios:
- id: income_valley
  role: primary
  expected: present
  strength: clear
  note: household flip; thresholds rescaled, confirm with checker
- {id: rmd_pressure, role: secondary, expected: present}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker}
opportunities:
- {scenario: income_valley, action: convert, years: [2026, taxable_exhausted_year], size_per_year: [24000.0, 54000.0]}
interactions:
- {a: income_valley, b: tax_torpedo, type: sequencing}
difficulty: 2
traps: []
expected_verdict: accepted
```
