```yaml
- Built from the IV P1 dials in references/claims.md, then the P5 settings.
- 'P5: high-tax state; the claim stays present and state tax changes the opportunity''s size.'
```

```yaml
permutation: IV-5
claim: income_valley
persona: newly_retired_couple
as_of: 2026-01
record_version: 0.1.0
helpers:
  _runway: {uniform: [5.5, 8.0]}
  _spouse_gap: {uniform_int: [0, 4]}
fields:
  retirement_year: {uniform_int: [2024, 2025]}
  planning_year: {expr: birth_year + 95}
  birth_year: {uniform_int: [1964, 1966]}
  spouse_birth_year: {expr: birth_year + _spouse_gap}
  ss_age: {choice: [70, 69], weights: [0.8, 0.2]}
  state: {choice: [CA, NY, NJ, OR, MN]}
  filing_status: {fixed: married}
  target_asset_mix: {uniform_int: [3, 6]}
  salary: {uniform: [150000, 300000]}
  salary_inflation_adjusted: {choice: [true, false], weights: [0.7, 0.3]}
  spouse_salary_share: {uniform: [0.0, 0.5]}
  ss_income: {uniform: [55000, 100000]}
  expenses: {uniform: [75000, 120000]}
  health_expenses: {uniform: [10000, 24000]}
  balance_pre: {uniform: [1200000, 2200000]}
  basis_balance: {fixed: 0}
  contribution_pre: {fixed: 0}
  balance_roth: {uniform: [0, 150000]}
  contribution_roth: {fixed: 0}
  backdoor_roth_available: {choice: [true, false], weights: [0.7, 0.3]}
  annuity_ok: {choice: [true, false], weights: [0.8, 0.2]}
  profit_share_percent: {fixed: 0}
  match_percent: {fixed: 0}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {fixed: 0}
  balance_taxable: {expr: _runway * (expenses + health_expenses)}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {fixed: 0}
  original_owner_birth_year: {fixed: null}
  original_owner_deceased_year: {fixed: null}
constraints:
- balance_pre / (balance_pre + balance_taxable + balance_roth) >= 0.55
- est_taxable_income(2026) <= 60800
- funded_ratio() <= 0.75
```

```yaml
plan_id_pattern: IV-5-{seed}
record_version: 0.1.0
scenarios:
- id: income_valley
  role: primary
  expected: present
  strength: clear
  note: state flip; size range changes
- {id: rmd_pressure, role: secondary, expected: present}
- {id: tax_torpedo, role: secondary, expected: present, note: confirm with checker}
opportunities:
- {scenario: income_valley, action: convert, years: [2026, taxable_exhausted_year], size_per_year: [40000, 90000]}
interactions:
- {a: income_valley, b: tax_torpedo, type: sequencing}
difficulty: 1
traps: []
expected_verdict: accepted
```
