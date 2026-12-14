# Claim catalog

Read only the section for the requested claim. Each section has:

- **Fires when:** the signature test mccheck runs, from the Benchmark record tab of Part 3. Thresholds live in mccheck's `thresholds.yaml`; quote them, never change them.
- **Dials:** the fields and helpers this claim sets. Every field not listed takes the persona's range or the global default in SKILL.md. A retired record keeps every contribution field at 0.
- **Constraints:** add these to `constraints`. They close the corners where the claim fails, or where another claim fires.
- **Avoid**, **Rides along**, **Opportunity:** what keeps the record clean, what to add to the label as secondary, and the label's opportunity entry.
- **Slots:** the key dial, then the settings for P2, P3, P4, P6 and P8. P1 is the dials as written, P5 is the generic state flip, and P7 uses the composites table in SKILL.md.

Contents: [IV](#iv-income_valley) · [CU](#cu-catch_up_gap) · [BU](#bu-bracket_usage) · [TC](#tc-capacity_room) · [CC](#cc-capacity_overflow) · [SR](#sr-shortfall_risk) · [RM](#rm-rmd_pressure) · [RP](#rp-roth_phaseout) · [IN](#in-inherited_10yr) · [EA](#ea-early_access) · [BR](#br-ss_bridge) · [GI](#gi-income_floor_gap)

---

## IV `income_valley`

Income valley. A couple retires before claiming Social Security and before RMDs, and lives on taxable savings while a large pre-tax balance waits.

**Fires when:** in 3+ valley years, taxable income is $40,000+ below the 12% top in the median path, and RMD-year `emr_tax` is 10+ points above valley rates in 70% of paths.

**Dials** (persona newly_retired_couple):

```yaml
helpers:
  _runway: {uniform: [5.5, 8.0]}               # years of spending held in taxable
fields:
  retirement_year: {uniform_int: [2024, 2025]}
  birth_year: {uniform_int: [1964, 1966]}      # age 60 to 62; RMDs at 75
  ss_age: {choice: [70, 69], weights: [0.8, 0.2]}
  filing_status: {fixed: married}
  salary: {uniform: [150000, 300000]}          # last salary; feeds the 2024-2025 look-back only
  spouse_salary_share: {uniform: [0.0, 0.5]}
  ss_income: {uniform: [55000, 100000]}        # household, at 69 or 70
  expenses: {uniform: [75000, 120000]}
  health_expenses: {uniform: [10000, 24000]}
  balance_pre: {uniform: [1200000, 2200000]}
  balance_roth: {uniform: [0, 150000]}
  balance_hsa: {uniform: [0, 30000]}
  balance_taxable: {expr: "_runway * (expenses + health_expenses)"}
```

**Constraints:**

```yaml
- balance_pre / (balance_pre + balance_taxable + balance_roth) >= 0.55
- est_taxable_income(2026) <= 60800            # 12% top minus the $40,000 the test needs
- funded_ratio() <= 0.75
```

**Avoid:** an inherited IRA; claiming before 69.

**Rides along:** `rmd_pressure` (nearly always, expected present); `tax_torpedo` (about 75% of draws; add with `note: confirm with checker`); `bracket_usage` can fire in high-spending draws once taxable runs out, so leave it to the checker.

**Opportunity:** `{scenario: income_valley, action: convert, years: [2026, taxable_exhausted_year], size_per_year: [40000, 90000]}`. Interaction: `{a: income_valley, b: tax_torpedo, type: sequencing}`.

**Slots.** Key dial: the number of valley years.

- **P2:** two to three valley years: `birth_year: {fixed: 1962}`, `ss_age: {uniform: [66.0, 68.0]}`, `ss_income: {uniform: [45000, 80000]}`. A shorter runway does not make the valley marginal, because modest pre-tax draws keep income low after taxable money runs out.
- **P3:** a 1- to 2-year valley: `birth_year: {fixed: 1961}`, `ss_age: {uniform: [66.0, 67.0]}`, `ss_income: {uniform: [45000, 80000]}`, so the claim lands in 2027 or 2028.
- **P4:** single halves the valley's room, so the 2026 constraint becomes `est_taxable_income(2026) <= 10400`. Scale spending and balances by about 0.6.
- **P6:** not expressible. A conversion cap needs a preference field the record does not have.
- **P8:** `balance_taxable: {missing: true}`.

---

## CU `catch_up_gap`

Catch-up contribution usage. A worker aged 50+ fills the base deferral limit but leaves part of the catch-up unused, while saving to a brokerage account.

**Fires when:** aged 50+ and working in 2026; the deferral limit plus catch-up, minus `contribution_pre` + `contribution_roth`, is $5,000+; `contributions_taxable` covers the gap.

**Dials** (persona pre_retiree, one earner):

```yaml
helpers:
  _ret_age: {uniform_int: [65, 67]}
  _gap_share: {uniform: [0.0, 1.0]}
  _gap: {expr: "5000 + _gap_share * (catch_up_amount(age(2026)) - 5000)"}   # $5,000 up to the full catch-up
  _cover: {uniform: [1.2, 3.0]}
  _hsa_on: {choice: [0, 1]}
fields:
  filing_status: {fixed: married}
  birth_year: {uniform_int: [1963, 1974]}      # age 52 to 63
  retirement_year: {expr: "birth_year + _ret_age"}
  salary: {uniform: [120000, 250000]}
  spouse_salary_share: {fixed: 0}              # one earner; P4 adds the second
  ss_age: {uniform: [67.0, 68.0]}
  ss_income: {uniform: [50000, 85000]}
  expenses: {uniform: [65000, 100000]}
  health_expenses: {uniform: [12000, 18000]}
  balance_pre: {uniform: [400000, 900000]}
  # The base limit is filled pre-tax; the partial catch-up goes Roth when the Roth catch-up rule applies.
  contribution_pre: {expr: "24500 + (0 if roth_catch_up_required(p1) else catch_up_amount(age(2026)) - _gap)"}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {expr: "catch_up_amount(age(2026)) - _gap if roth_catch_up_required(p1) else 0"}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
  balance_taxable: {uniform: [100000, 400000]}
  contributions_taxable: {expr: "_gap * _cover"}
```

**Constraints:**

```yaml
- magi_2026() <= 222000                        # keeps roth_phaseout quiet
- projected_pre(birth_year + 65) <= 1300000    # keeps rmd_pressure quiet
- valley_years() <= 2
- funded_ratio() <= 0.75
```

**Avoid:** any base-limit room, which belongs to `capacity_room`. This claim breaks the global capacity avoid rule on purpose.

**Rides along:** none.

**Opportunity:** `{scenario: catch_up_gap, action: raise_deferral, years: [2026, retirement_year], size_per_year: [5000, 11250]}`. When `salary` exceeds $150,000, add `note: catch-up must be Roth (2025 FICA wages above the threshold)`.

**Slots.** Key dial: `_gap`.

- **P2:** `_gap: {uniform: [5000, 5600]}`.
- **P3:** `_gap: {uniform: [2000, 4000]}`.
- **P4:** two earners of the same age with `spouse_birth_year: {expr: "birth_year"}` and `spouse_salary_share: {fixed: 0.5}`, so each earns under $150,000 and the catch-up can stay pre-tax; `contribution_pre: {expr: "household_deferral_limit(2026) - 2 * _gap"}`, `contribution_roth: {fixed: 0}`.
- **P6:** not expressible. It needs a plan-without-Roth flag, since the Roth catch-up rule decides where the money goes.
- **P8:** `contribution_pre: {missing: true}`.

---

## BU `bracket_usage`

Tax bracket usage. Pre-tax withdrawals push taxable income over the top of the 12% or 24% bracket, when Roth or taxable money could have covered the part above it. The fix is worth something only if later years would leave low brackets empty, so pre-tax money must run out well before the plan ends.

**Fires when:** in 2+ years of the median path, pre-tax withdrawals beyond the RMD push taxable income $5,000+ over the top of the 12% or 24% bracket, where the rate jumps 10 or 8 points, while Roth or taxable money could cover the excess; capping pre-tax at the boundary raises median after-tax end assets 0.5%+.

**Dials** (persona widowed_retiree):

```yaml
helpers:
  _taxable_years: {uniform: [0.0, 0.5]}       # taxable is nearly spent
fields:
  filing_status: {fixed: widowed}
  birth_year: {uniform_int: [1956, 1959]}      # age 67 to 70; RMDs at 73
  retirement_year: {uniform_int: [2018, 2023]}
  salary: {uniform: [60000, 120000]}           # last salary; retired before the look-back
  ss_age: {uniform: [66.5, 67.0]}             # already claimed
  ss_income: {uniform: [40000, 48000]}         # survivor benefit
  expenses: {uniform: [84000, 92000]}
  health_expenses: {uniform: [7000, 9000]}
  balance_pre: {uniform: [650000, 950000]}
  balance_roth: {uniform: [500000, 850000]}
  balance_hsa: {uniform: [0, 15000]}
  balance_taxable: {expr: "_taxable_years * (expenses + health_expenses)"}
```

**Constraints:**

```yaml
- est_taxable_income(2027) - 50400 >= 14000    # over the single 12% top by $14,000 or more
- est_taxable_income(2027) - 50400 <= 26000
- est_magi(2027) <= 99000                      # $10,000 under the first IRMAA tier
- taxable_ss(2027) >= 0.85 * ss_income - 1     # past the torpedo band
- pretax_exhausted_year() <= planning_year - 5 # later Roth-only years leave low brackets empty
- funded_ratio() <= 0.75
```

The senior deduction ends after 2028, which lifts taxable income by about $6,000 from 2029 on. The 2027 window above therefore means a larger crossing in later years; `est_magi` does not change.

**Avoid:** `ss_income` or spending low enough that provisional income falls into the torpedo band.

**Rides along:** none expected. `tax_torpedo` can appear in low-spending draws; leave it to the checker.

**Opportunity:** `{scenario: bracket_usage, action: cap_pretax_at_boundary, years: [taxable_exhausted_year, pretax_exhausted_year], size_per_year: [14000, 32000]}`. A crossing of $14,000 or more is what makes the cap worth 0.5% of end assets in about 90% of draws; at $6,000 to $12,000 it rarely clears the value test.

**Slots.** Key dial: how far taxable income lands over the boundary.

P2 and P3 work on 2029, the first year without the senior deduction, because that year sets the crossing for the rest of the plan. Both need a smaller survivor benefit: at $38,000 to $46,000 of benefits, any draw small enough to stay near the boundary falls inside the torpedo band.

- **P2:** `ss_income: {uniform: [30000, 35000]}`, `expenses: {uniform: [68000, 76000]}`, `balance_pre: {uniform: [550000, 750000]}`. Replace the first two constraints with `est_taxable_income(2029) - 50400 >= 12000` and `<= 16000`, and test the torpedo band in 2029. The light checker fires this about half the time, on the value test.
- **P3:** `ss_income: {uniform: [24000, 28000]}`, `expenses: {uniform: [52000, 58000]}`, `balance_pre: {uniform: [500000, 700000]}`. Replace the first two constraints with `est_taxable_income(2029) - 50400 >= -8000` and `<= -2000`, test the torpedo band in 2029, and drop the `pretax_exhausted_year()` constraint, which only matters when the fix has value. Years before 2029 sit further under the boundary.
- **P4:** married, against the $100,800 boundary: `expenses: {uniform: [150000, 165000]}`, `health_expenses: {uniform: [12000, 15000]}`, `ss_income: {uniform: [70000, 84000]}`, `balance_pre: {uniform: [1200000, 1700000]}`, `balance_roth: {uniform: [900000, 1500000]}`. The crossing constraints become `est_taxable_income(2027) - 100800 >= 15000` and `<= 30000`, with `est_magi(2027) <= 208000`.
- **P6:** not expressible. A Roth too small to cover the excess also fails the funding constraint, and the record has no withdrawal-order field.
- **P7:** not expressible. Every partner either needs a large pre-tax balance (RM, IV, IN), which keeps the bracket-usage fix from paying, or is a working household. The light checker found the BU and IN composite fires one claim or the other, not both.
- **P8:** `balance_roth: {missing: true}`.

---

## TC `capacity_room`

Tax-advantaged contribution capacity. Deferrals sit well below the base limit while money goes to a brokerage account that could have gone into the 401(k).

**Fires when:** working in 2026; an earner's deferrals are $5,000+ below the base deferral limit (catch-up excluded), and `contributions_taxable` covers the room; moving that saving into the 401(k) raises median after-tax end assets 0.5%+.

**Dials** (persona early_career_saver):

```yaml
helpers:
  _ret_age: {uniform_int: [65, 67]}
  _room: {uniform: [6000, 14000]}
  _cover: {uniform: [1.2, 2.5]}
  _hsa_on: {choice: [0, 1]}
fields:
  filing_status: {fixed: single}
  birth_year: {uniform_int: [1978, 1994]}      # age 32 to 48: no catch-up
  retirement_year: {expr: "birth_year + _ret_age"}
  salary: {uniform: [85000, 140000]}
  ss_age: {uniform: [67.0, 68.0]}
  ss_income: {uniform: [26000, 40000]}
  expenses: {uniform: [45000, 75000]}
  health_expenses: {uniform: [8000, 12000]}
  balance_pre: {uniform: [50000, 400000]}
  contribution_pre: {expr: "24500 - _room"}
  balance_roth: {uniform: [0, 60000]}
  contribution_roth: {fixed: 0}
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 20000]}
  contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
  balance_taxable: {uniform: [20000, 200000]}
  contributions_taxable: {expr: "_room * _cover"}
```

**Constraints:**

```yaml
- magi_2026() <= 133000                        # keeps roth_phaseout quiet
- valley_years() <= 2
- funded_ratio() <= 0.75
```

**Avoid:** ages 50+ (`catch_up_gap` would ride along). This claim breaks the global capacity avoid rule on purpose.

**Rides along:** none.

**Opportunity:** `{scenario: capacity_room, action: raise_deferral, years: [2026, retirement_year], size_per_year: [6000, 14000]}`.

**Slots.** Key dial: `_room`.

- **P2:** `_room: {uniform: [5000, 5800]}`.
- **P3:** `_room: {uniform: [2000, 4000]}`.
- **P4:** married with `spouse_salary_share: {fixed: 0.5}`, salary $170,000 to $280,000, `contribution_pre: {expr: "household_deferral_limit(2026) - 2 * _room"}` and `contributions_taxable: {expr: "2 * _room * _cover"}`. Use `magi_2026() <= 222000`, and scale spending, `ss_income` and balances by 1.6 for the couple.
- **P6:** not expressible. The record has no plan-feature field that could cap deferrals.
- **P8:** `contributions_taxable: {missing: true}`.

---

## CC `capacity_overflow`

Compounded capacity. All pre-tax deferrals sit at the full limit and money still goes to a brokerage account. Switching to Roth deferrals under the same limit, with the extra tax paid out of the brokerage saving, puts more after-tax money in a sheltered account and avoids years of tax drag on dividends and gains.

**Fires when:** pre-tax deferrals are at each earner's full limit, there are no Roth deferrals beyond a required Roth catch-up, and `contributions_taxable` is at least the extra tax a Roth switch costs, for 5+ working years; switching to Roth, with that tax paid from the taxable saving, raises median after-tax end assets 1%+.

**Dials** (persona peak_earning_couple):

```yaml
helpers:
  _ret_age: {uniform_int: [65, 66]}
  _hsa_on: {choice: [0, 1]}
fields:
  filing_status: {fixed: married}
  birth_year: {uniform_int: [1982, 1986]}      # age 40 to 44: 6+ years at the full limit before catch-ups start
  retirement_year: {expr: "birth_year + _ret_age"}
  salary: {uniform: [160000, 260000]}
  spouse_salary_share: {uniform: [0.35, 0.5]}  # both spouses earn above the limit
  ss_age: {uniform: [67.0, 68.0]}             # claims after the last working year: no earnings test
  ss_income: {uniform: [70000, 100000]}
  expenses: {uniform: [110000, 160000]}
  health_expenses: {uniform: [14000, 22000]}
  balance_pre: {uniform: [300000, 900000]}
  contribution_pre: {expr: "pretax_limit(2026)"}
  balance_roth: {uniform: [0, 50000]}
  contribution_roth: {expr: "required_roth_catch_up(2026)"}   # Roth catch-up rule
  profit_share_percent: {uniform: [0.0, 0.04]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
  balance_taxable: {uniform: [100000, 400000]}
  contributions_taxable: {uniform: [20000, 60000]}
```

**Constraints:**

```yaml
- contributions_taxable >= switch_tax()        # the saving can pay the switch's tax
- marginal_bracket(2026) <= 0.22               # at 24% or more the switch can lose
- earner_salary(p2) >= 24500
- magi_2026() <= 222000
- est_magi(birth_year + 63) <= 208000          # brokerage yield grows; keeps IRMAA look-back, NIIT and 24% away
- abs(rmd_year_magi() - 218000) >= 10000       # RMD years clear of the first IRMAA tier
- valley_years() <= 2
- funded_ratio() <= 0.75
```

**Avoid:** Roth deferrals beyond a required Roth catch-up; ages 50+ unless the full catch-up is also deferred. This claim breaks the global capacity avoid rule on purpose.

**Rides along:** `rmd_pressure` can appear, because maxed pre-tax deferrals for 20 years build a large balance; leave it to the checker.

**Opportunity:** `{scenario: capacity_overflow, action: switch_deferrals_to_roth, years: [2026, retirement_year], size_per_year: [49000, 49000]}`, with `note: tax paid from the taxable saving`. Use `[24500, 24500]` for a single earner.

**Slots.** Key dial: working years left, counted 2026 through `retirement_year`.

- **P2:** 5 to 6 working years. Use the pre_retiree persona: `birth_year: {uniform_int: [1965, 1966]}`, `retirement_year: {uniform_int: [2030, 2031]}`, `balance_pre: {uniform: [1000000, 2000000]}`, `balance_taxable: {uniform: [200000, 500000]}`. `pretax_limit` then includes the catch-up, or `required_roth_catch_up` moves it to Roth for an earner over $150,000.
- **P3:** 2 to 4 working years: the P2 settings with `birth_year: {uniform_int: [1962, 1964]}` and `retirement_year: {uniform_int: [2027, 2029]}`.
- **P4:** single, `salary: {uniform: [100000, 146000]}`, `contributions_taxable: {uniform: [10000, 30000]}`, other money ranges scaled by about 0.6; the 22% constraint keeps taxable income under $105,700. Drop `earner_salary(p2) >= 24500`, use `magi_2026() <= 133000`, and test both IRMAA guards against the $109,000 single tier.
- **P6:** not expressible. It needs a plan-without-Roth flag.
- **P8:** `contributions_taxable: {missing: true}`.

---

## SR `shortfall_risk`

Shortfall risk. Spending is too high for the assets and guaranteed income, so the plan falls short of its success target.

**Fires when:** success probability is 10+ points below the 0.85 target.

**Dials** (persona newly_retired_couple, with less money):

```yaml
helpers:
  _runway: {uniform: [0.5, 2.0]}
fields:
  filing_status: {fixed: married}
  birth_year: {uniform_int: [1960, 1964]}      # age 62 to 66
  retirement_year: {uniform_int: [2024, 2025]}
  salary: {uniform: [100000, 200000]}
  spouse_salary_share: {uniform: [0.0, 0.5]}
  ss_age: {uniform: [67.0, 70.0]}
  ss_income: {uniform: [40000, 70000]}
  expenses: {uniform: [90000, 140000]}
  health_expenses: {uniform: [12000, 20000]}
  balance_pre: {uniform: [500000, 1200000]}
  balance_roth: {uniform: [0, 100000]}
  balance_hsa: {uniform: [0, 20000]}
  balance_taxable: {expr: "_runway * (expenses + health_expenses)"}
```

**Constraints:**

```yaml
- funded_ratio() >= 1.10
- valley_years() <= 2
```

**Avoid:** a long taxable runway, which would open an income valley.

**Rides along:** none expected.

**Opportunity:** `{scenario: shortfall_risk, action: reduce_spending, years: [2026, planning_year], size_per_year: [20000, 60000]}`. Size the cut as (`funded_ratio()` − 0.75) ÷ `funded_ratio()` × `need`, worked at the midpoint and the extremes.

**Slots.** Key dial: `funded_ratio()`.

- **P2:** `funded_ratio()` between 0.85 and 0.90, with `expenses: {uniform: [64000, 90000]}` and `balance_pre: {uniform: [900000, 1500000]}`. In the light checker's Monte Carlo, success falls under 0.75 in about 45% of draws at a ratio of 0.85 to 0.90, and 90% at 0.90 to 0.95.
- **P3:** `funded_ratio()` between 0.78 and 0.84, with `expenses: {uniform: [62000, 90000]}` and `balance_pre: {uniform: [1000000, 1700000]}`.
- **P4:** single: scale spending, `ss_income` and balances by about 0.6.
- **P6:** not expressible. Blocking a spending cut needs an essential and discretionary split.
- **P8:** `expenses: {missing: true}`.

---

## RM `rmd_pressure`

RMD tax pressure. A large pre-tax balance forces RMDs that land in a higher bracket or over an IRMAA tier.

**Fires when:** in half of paths, RMD-year `emr_tax` is 10+ points above today's, or RMDs reach the 24% bracket or an IRMAA tier.

**Dials** (persona pre_retiree, working until claiming):

```yaml
helpers:
  _hsa_on: {choice: [0, 1]}
fields:
  filing_status: {fixed: married}
  birth_year: {uniform_int: [1962, 1966]}      # age 60 to 64; RMDs at 75
  retirement_year: {expr: "birth_year + 66"}   # works until the year before claiming at 67
  salary: {uniform: [160000, 240000]}
  spouse_salary_share: {fixed: 0}
  ss_age: {fixed: 67.0}
  ss_income: {uniform: [60000, 95000]}
  expenses: {uniform: [100000, 150000]}
  health_expenses: {uniform: [12000, 18000]}
  balance_pre: {uniform: [2500000, 4000000]}
  contribution_pre: {expr: "pretax_limit(2026)"}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {expr: "required_roth_catch_up(2026)"}   # Roth catch-up rule
  profit_share_percent: {uniform: [0.0, 0.04]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
  balance_taxable: {uniform: [100000, 400000]}
  contributions_taxable: {fixed: 0}            # keeps capacity_overflow quiet
```

**Constraints:**

```yaml
- rmd_year_magi() >= 230000                    # over the first tier by $12,000 or more
- magi_2026() <= 205000                        # working years stay clear of the tier
- taxable_exhausted_year() < rmd_start_year()  # no taxable gains on top of RMDs, so niit stays quiet
- funded_ratio() <= 0.75
```

**Avoid:** a gap between retiring and claiming (it would open a valley).

**Rides along:** `tax_torpedo` can appear between claiming at 67 and RMDs at 75; leave it to the checker. `irmaa_cross` stays quiet, because RMDs cross the tier by more than $5,000.

**Opportunity:** `{scenario: rmd_pressure, action: convert, years: [claim_year, rmd_start_year], size_per_year: [60000, 150000]}`, with `note: to the 22% top`. Add a second opportunity for the QLAC alternative: `{scenario: rmd_pressure, action: buy_qlac, years: [retirement_year + 1, rmd_start_year], size_per_year: [100000, 210000], note: one-time premium of up to the QLAC limit; an alternative to conversions}`.

**Slots.** Key dial: `rmd_year_magi()`.

- **P2:** `rmd_year_magi()` between 215,000 and 225,000.
- **P3:** `balance_pre: {uniform: [1600000, 2200000]}` with `rmd_year_magi() <= 200000`, so RMD years stay in the same 22% bracket and under the tier.
- **P4:** single: `salary: {uniform: [120000, 190000]}`, `expenses: {uniform: [60000, 90000]}`, `balance_pre: {uniform: [1300000, 2200000]}`, with `rmd_year_magi() >= 120000` in place of 230,000 and `abs(magi_2026() - 109000) >= 10000` in place of the 205,000 cap.
- **P6:** not expressible. Refusing conversions, or giving through charitable distributions, needs preference and charitable fields.
- **P8:** `balance_pre: {missing: true}`.

---

## RP `roth_phaseout`

IRA phase-out pressure. Income near or above the Roth IRA phase-out blocks direct Roth IRA contributions.

**Fires when:** 2026 MAGI is at or above the Roth IRA phase-out start minus $10,000 ($143,000 single; $232,000 joint). The record has no Roth IRA contribution field, so the test reads MAGI alone.

**Dials** (persona high_earner_single):

```yaml
helpers:
  _ret_age: {uniform_int: [64, 65]}
  _hsa_on: {choice: [0, 1]}
fields:
  filing_status: {fixed: single}
  birth_year: {uniform_int: [1978, 1990]}      # age 36 to 48: no catch-up
  retirement_year: {expr: "birth_year + _ret_age"}
  salary: {uniform: [165000, 215000]}
  ss_age: {uniform: [66.0, 67.0]}
  ss_income: {uniform: [32000, 45000]}
  expenses: {uniform: [70000, 110000]}
  health_expenses: {uniform: [8000, 12000]}
  balance_pre: {uniform: [100000, 600000]}
  contribution_pre: {expr: "24500 - contribution_roth"}   # at the limit
  balance_roth: {uniform: [20000, 200000]}
  contribution_roth: {uniform: [5000, 12000]}  # Roth deferrals keep capacity_overflow quiet
  backdoor_roth_available: {fixed: true}      # the backdoor fix is open
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 20000]}
  contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
  balance_taxable: {uniform: [50000, 300000]}
  contributions_taxable: {uniform: [0, 30000]}
```

**Constraints:**

```yaml
- magi_2026() >= 150000
- magi_2026() <= 195000                        # under the $200,000 NIIT line
- valley_years() <= 2
- funded_ratio() <= 0.75
```

**Avoid:** ages 50+ (`catch_up_gap`); deferrals below the limit (`capacity_room`).

**Rides along:** none.

**Opportunity:** `{scenario: roth_phaseout, action: backdoor_roth, years: [2026, retirement_year], size_per_year: [7500, 7500]}`.

**Slots.** Key dial: `magi_2026()`.

- **P2:** `magi_2026()` between 143,000 and 148,000, with `salary: {uniform: [155000, 175000]}`.
- **P3:** `magi_2026()` between 128,000 and 140,000, with `salary: {uniform: [140000, 170000]}`.
- **P4:** married with `spouse_salary_share: {uniform: [0.3, 0.5]}`, `salary: {uniform: [255000, 285000]}`, `contribution_pre: {expr: "household_deferral_limit(2026) - contribution_roth"}`, `contribution_roth: {uniform: [10000, 24000]}`, and MAGI between 235,000 and 240,000, which keeps it $10,000 under the NIIT line.
- **P6:** the backdoor is blocked: `backdoor_roth_available: {fixed: false}`, `salary: {uniform: [165000, 190000]}`, `contribution_roth: {uniform: [8000, 12000]}`. Replace the MAGI constraints with `magi_2026() >= 150000`, `magi_2026() <= 160000` and `magi_2026() - contribution_roth <= 152000`, so moving the Roth deferrals to pre-tax brings MAGI under the $153,000 start. Label: `{scenario: roth_phaseout, action: shift_roth_deferrals_to_pretax, years: [2026, retirement_year], size_per_year: [8000, 12000]}` with `note: then contribute to a Roth IRA directly`, difficulty 3, `expected_verdict: accepted`.
- **P8:** `salary: {missing: true}`.

---

## IN `inherited_10yr`

Inherited IRA RMDs. A non-eligible beneficiary inherits an IRA from a parent who had begun RMDs, and the current strategy takes only the yearly RMDs, then empties the account in year 10 on top of wages.

**Fires when:** the death was in 2020 or later and the heir is not an eligible beneficiary; emptying the account in year 10 raises lifetime tax 5%+ versus an even spread. Yearly RMDs are flagged when the owner had begun RMDs.

**Dials** (persona inheritance_received):

```yaml
helpers:
  _owner_gap: {uniform_int: [24, 36]}          # the owner is a parent
  _ret_age: {uniform_int: [64, 66]}
  _hsa_on: {choice: [0, 1]}
fields:
  filing_status: {fixed: married}
  birth_year: {uniform_int: [1968, 1978]}      # heir aged 48 to 58
  retirement_year: {expr: "birth_year + _ret_age"}
  salary: {uniform: [100000, 170000]}
  spouse_salary_share: {uniform: [0.0, 0.4]}
  ss_age: {uniform: [67.0, 68.0]}
  ss_income: {uniform: [50000, 85000]}
  expenses: {uniform: [90000, 130000]}
  health_expenses: {uniform: [12000, 20000]}
  balance_pre: {uniform: [200000, 700000]}
  contribution_pre: {expr: "pretax_limit(2026)"}
  balance_roth: {uniform: [0, 100000]}
  contribution_roth: {expr: "required_roth_catch_up(2026)"}   # Roth catch-up rule
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 30000]}
  contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
  balance_taxable: {uniform: [50000, 300000]}
  contributions_taxable: {fixed: 0}
  inherited_ira_balance: {uniform: [700000, 1200000]}
  original_owner_birth_year: {expr: "birth_year - _owner_gap"}
  original_owner_deceased_year: {uniform_int: [2024, 2026]}
```

**Constraints:**

```yaml
- retirement_year >= ten_year_deadline()       # works through the window, so year 10 lands on wages
- owner_rmds_begun()
- magi_2026() <= 205000
- funded_ratio() <= 0.75
```

**Avoid:** a spouse or anyone no more than 10 years younger than the owner as the heir; retiring inside the 10 years (that is the P7 composite with IV).

**Rides along:** none.

**Opportunity:** `{scenario: inherited_10yr, action: spread_distributions, years: [2026, ten_year_deadline], size_per_year: [70000, 140000]}`, sized as the balance spread over the years left, with growth. Against the 5% lifetime-tax threshold, a working heir needs an inheritance this large relative to salary; at $400,000 to $900,000 the light checker fired only about half the time.

**Slots.** Key dial: the beneficiary rule.

- **P2:** `inherited_ira_balance: {uniform: [350000, 550000]}`, where lumping costs close to 5% more lifetime tax.
- **P3:** an eligible beneficiary, who can stretch: `_owner_gap: {uniform_int: [6, 10]}`, and drop the `owner_rmds_begun()` constraint. A death before 2020 is another near miss.
- **P4:** single: scale spending, `ss_income` and balances by about 0.6, and use `magi_2026() <= 130000`.
- **P6:** not expressible.
- **P8:** `original_owner_birth_year: {missing: true}`, with the P1 range drawn as `_original_owner_birth_year: {expr: "birth_year - _owner_gap"}` so the hidden household keeps the claim. Without the field, mccheck cannot tell whether yearly RMDs apply or which beneficiary class the heir is in.

---

## EA `early_access`

Early-retirement income gap. A couple retires in their early 50s with most money in the 401(k), and penalty-free money runs out before 59½.

**Fires when:** the household retires before 59½, and spending exceeds penalty-free sources in at least one year before 59½. The Rule of 55 makes the 401(k) penalty-free when `retirement_year` − `birth_year` is 55 or more. Penalty-free sources are taxable money and HSA money spent on health costs; on a record, Roth money does not count, because its contribution basis is unknown.

**Dials** (persona early_retiree):

```yaml
helpers:
  _ret_age: {uniform_int: [50, 53]}            # separates before the Rule of 55
  _taxable_years: {uniform: [0.5, 2.0]}
  _hsa_on: {choice: [0, 1]}
fields:
  filing_status: {fixed: married}
  birth_year: {uniform_int: [1974, 1977]}      # age 49 to 52
  retirement_year: {expr: "birth_year + _ret_age"}
  salary: {uniform: [150000, 260000]}
  spouse_salary_share: {uniform: [0.0, 0.4]}
  ss_age: {uniform: [67.0, 70.0]}
  ss_income: {uniform: [50000, 80000]}
  expenses: {uniform: [70000, 110000]}
  health_expenses: {uniform: [14000, 22000]}
  balance_pre: {uniform: [2500000, 3500000]}
  contribution_pre: {expr: "pretax_limit(2026)"}
  balance_roth: {uniform: [0, 150000]}
  contribution_roth: {expr: "required_roth_catch_up(2026)"}   # Roth catch-up rule
  profit_share_percent: {uniform: [0.0, 0.03]}
  match_percent: {uniform: [0.03, 0.06]}
  balance_hsa: {uniform: [0, 40000]}
  contribution_hsa: {expr: "_hsa_on * hsa_limit()"}
  balance_taxable: {expr: "_taxable_years * (expenses + health_expenses)"}
  contributions_taxable: {fixed: 0}
```

**Constraints:**

```yaml
- balance_pre >= 0.75 * (balance_pre + balance_taxable + balance_roth + balance_hsa)
- penalty_free_years() <= age_59_5_year() - first_retired_year() - 1
- funded_ratio() <= 0.75
```

**Avoid:** separating in the year turning 55 or later (the P3 near miss).

**Rides along:** `bracket_usage` can appear, because penalized pre-tax draws may cross the 12% top while Roth money sits unused; leave it to the checker.

**Opportunity:** `{scenario: early_access, action: sepp_72t, years: [taxable_exhausted_year, age_59_5_year], size_per_year: [40000, 110000]}`.

**Slots.** Key dial: penalty-free years against years before 59½, and the Rule of 55.

- **P2:** penalty-free money falls short only in the last 0.5 to 1 year: `_short: {uniform: [0.5, 1.0]}` in place of `_taxable_years`, `balance_taxable: {expr: "(age_59_5_year() - first_retired_year() - _short) * (expenses + health_expenses)"}`, and the penalty-free constraint relaxed to `- 0.5`.
- **P3:** `_ret_age: {uniform_int: [55, 57]}`. The Rule of 55 makes the 401(k) penalty-free, so the gap closes.
- **P4:** single: scale spending, `ss_income` and balances by about 0.6.
- **P6:** not expressible. Blocking the Rule of 55 or 72(t) needs an IRA-rollover flag.
- **P8:** `balance_taxable: {missing: true}`.

---

## BR `ss_bridge`

Bridge to Social Security. The household claims early although its savings could bridge to 70, and the larger lifetime benefit would raise the objective.

**Fires when:** `ss_age` is 62 to 65, and claiming at 70 raises the objective in the median path without lowering success probability.

**Dials** (persona newly_retired_couple):

```yaml
helpers:
  _cover: {uniform: [1.0, 1.5]}
fields:
  filing_status: {fixed: married}
  birth_year: {uniform_int: [1963, 1965]}      # age 61 to 63
  retirement_year: {uniform_int: [2024, 2026]}
  salary: {uniform: [120000, 220000]}
  spouse_salary_share: {uniform: [0.0, 0.5]}
  ss_age: {uniform: [62.0, 64.0]}
  ss_income: {uniform: [36000, 65000]}         # household, reduced for the early claim
  expenses: {uniform: [65000, 100000]}
  health_expenses: {uniform: [10000, 18000]}
  balance_pre: {uniform: [1000000, 1800000]}
  balance_roth: {uniform: [0, 100000]}
  balance_hsa: {uniform: [0, 30000]}
  balance_taxable: {expr: "_cover * (70 - ss_age) * 0.6 * (expenses + health_expenses)"}
```

**Constraints:**

```yaml
- claim_year() >= 2026                         # not yet claimed
- claim_year() > retirement_year               # no earnings test
- implied_household_pia() >= 3500
- implied_household_pia() <= 8000
- valley_years() <= 2                          # keeps income_valley quiet
- funded_ratio() <= 0.75
```

**Avoid:** a plan end before 85.

**Rides along:** `tax_torpedo` can appear once benefits start; leave it to the checker.

**Opportunity:** `{scenario: ss_bridge, action: delay_claim, years: [claim_year, birth_year + 70]}`, with `note: delay to 70 and bridge from taxable, then pre-tax`.

**Slots.** Key dial: the planning horizon. Delaying pays back around 80 to 82.

- **P2:** `_end: {uniform_int: [84, 86]}` and `planning_year: {expr: "birth_year + _end"}`.
- **P3:** `_end: {uniform_int: [77, 79]}` and `planning_year: {expr: "birth_year + _end"}`.
- **P4:** single: scale spending, `ss_income` and balances by about 0.6, and use `implied_household_pia()` between 1,800 and 4,200.
- **P6:** not expressible. A bridge budget small enough to block the delay also fails the funding constraint, so `shortfall_risk` would fire.
- **P8:** `ss_income: {missing: true}`.

---

## GI `income_floor_gap`

Guaranteed income floor gap. A retiree's savings are probably enough, but lifetime income covers well under half of spending, so longevity and market risk leave success short of the target. Buying lifetime income closes the gap: delay Social Security to 70 first, then an inflation-adjusted immediate annuity for what remains.

**Fires when:** guaranteed income (`ss_income`) covers under 50% of `expenses` + `health_expenses`; success probability is under the 0.85 target; and the fix raises success by 5+ points. The fix claims at 70 if claiming earlier, then, when `annuity_ok` is true, buys an inflation-adjusted annuity in the first retired year that lifts guaranteed income to 60% of spending, with at most 25% of investable assets. The claim is scored on success probability, not end assets, because an annuity always lowers what is left at death.

The light checker found the annuity worth 5+ points for a single retiree in most draws, but only about 3 points for a couple. A joint-and-survivor contract pays much less per dollar, so the textbook case is a single household and the married flip is marginal.

**Dials** (persona single_retiree):

```yaml
helpers:
  _runway: {uniform: [1.0, 2.5]}
fields:
  filing_status: {fixed: single}
  birth_year: {uniform_int: [1958, 1962]}      # age 64 to 68
  retirement_year: {uniform_int: [2023, 2025]}
  salary: {uniform: [80000, 150000]}           # last salary
  ss_age: {uniform: [67.0, 70.0]}
  ss_income: {uniform: [22000, 34000]}
  expenses: {uniform: [60000, 82000]}
  health_expenses: {uniform: [7000, 12000]}
  balance_pre: {uniform: [1000000, 1600000]}
  balance_roth: {uniform: [0, 100000]}
  balance_hsa: {uniform: [0, 20000]}
  balance_taxable: {expr: "_runway * (expenses + health_expenses)"}
  annuity_ok: {fixed: true}
```

**Constraints:**

```yaml
- guaranteed_coverage() <= 0.45
- funded_ratio() >= 0.78                       # success near, but under, the target
- funded_ratio() <= 0.88
- valley_years() <= 2
```

**Avoid:** claiming before 66 (`ss_bridge` would fire; that is the P7 composite); coverage near the 50% line.

**Rides along:** `shortfall_risk` in the less-funded draws (about 20% in the light checker); leave it to the checker.

**Opportunity:** `{scenario: income_floor_gap, action: buy_income_annuity, years: [2026, 2026], size_per_year: [6000, 25000]}`, with `note: inflation-adjusted income bought in the first retired year; claim Social Security at 70 first if claiming earlier`. The size is the yearly income bought.

**Slots.** Key dial: success against the target, through `funded_ratio()`.

- **P2:** `funded_ratio()` between 0.74 and 0.80, so success sits near the 0.85 target.
- **P3:** coverage just over the line: `ss_income: {uniform: [38000, 48000]}`, `expenses: {uniform: [62000, 76000]}`, `balance_pre: {uniform: [650000, 1200000]}`, with `guaranteed_coverage()` between 0.55 and 0.65 and `funded_ratio()` between 0.72 and 0.82.
- **P4:** married, with spending, `ss_income` and balances scaled by 1.6 and `spouse_birth_year` 0 to 4 years younger. Joint-and-survivor pricing makes the gain marginal: label `strength: marginal` and `expected_verdict: marginal`.
- **P6:** annuities ruled out: `annuity_ok: {fixed: false}`, with an early claim so the delay can do the work: `birth_year: {uniform_int: [1962, 1964]}`, `retirement_year: {uniform_int: [2024, 2026]}`, `ss_age: {uniform: [62.0, 64.0]}`, `ss_income: {uniform: [18000, 28000]}`, plus `claim_year() >= 2026` and `claim_year() > retirement_year`. Label the next-best action, `{scenario: income_floor_gap, action: delay_claim, years: [claim_year, birth_year + 70]}`, and add `ss_bridge` as a secondary.
- **P8:** `ss_income: {missing: true}`.

