# The 12 married specs, their draws, and a pilot spec

Read-only map, written 2026-12-07. I edited nothing under `replay_scope/broad`, `integrate/` or the repo. Files I made, all in this folder:

- `draw_married.py` draws the records and writes `married_draws.json`. It uses no Owl solve. It takes about 3 s.
- `married_draws.json` has 96 records: 12 specs x 8 draws. Each record has its raw values, the helpers (`_spouse_gap`, `_runway`, `_cover`, `_taxable_years`) and the derived numbers used below. It also has `single_calibration`: the funded ratio of each of the 48 single records, next to what Owl did with that record.
- `vcases_couples.py` builds the seven two-person vcases plans in memory, with no solve, and writes `vcases_couples.json`.
- `probe_sr2.py` is one maxSpending solve on the hardest SR-2 draw. **It did not run.** A 4-worker grid (`a6_grid_fill.py mc100`) took `perf/cpu.lock` at 02:26. The probe waited for the lock until my 175 s timeout and wrote nothing. Following the brief, I then stopped solving.

Path shorthands:

- `specs/` = `integrate/benchmark/ranges/specs/`
- `mcc/` = `integrate/benchmark/mccheck_lite/`
- `B/` = `replay_scope/broad/`
- `owl/` = `integrate/.venv/lib/python3.13/site-packages/owlplanner/`
- `adapter/` = `integrate/src/analyst_agent/engines/owl/`
- `V` = `perf/damping/verify/vcases.py`

Two sibling notes sit in this folder: `owl_married.md` (Owl's two-person model) and `replay_single_assumptions.md`. I use their findings where noted and do not repeat them.

## Bottom line

1. **Eleven of the 12 specs are one persona.** `newly_retired_couple` covers IV-1, IV-2, IV-3, IV-5, IV-7, SR-1, SR-2, SR-3, SR-5, SR-7 and BR-7. BU-4 is a widowed retiree flipped to married. Three married specs are exact flips of single specs the broad run already ran:
   - IV-4 is IV-1 flipped to single, with money x 0.6.
   - SR-4 is SR-1 flipped to single, with money x 0.6.
   - BU-4 is BU-1 flipped to married, with money about x 1.75.

   The source is `diff` of the YAMLs and `specs/IV-4.md:3`, `specs/SR-4.md:3` and `specs/BU-4.md:3`.
2. **Same draw rule, same records.** I used `sample(params, 8, zlib.crc32(spec.encode()))` (`B/cases/catalog.py:54-58`). All 96 records match the sibling's `probe_ss.json` draw for draw, at that file's rounding.
3. **The converter refuses nothing else.** `convert.check_record` (`B/cases/convert.py:98-129`) refuses none of the 96 records once the married refusal is set aside. I checked this by running it on a copy with `filing_status` set to single and no spouse. Every draw is retired (latest `retirement_year` 2025), with no contributions, no inherited IRA and no basis.
4. **Feasibility at the need follows the funded ratio.** No married record was solved by me; the evidence is indirect.
   - **Likely feasible: BR-7, BU-4, IV-1, IV-2, IV-3, IV-5 and IV-7** (56 records). Every draw has `funded_ratio() <= 0.75`. That is the band where all 40 single records solved (funded ratios 0.00 to 0.75). The sibling solved IV-1_r3 at its need in 1.02 s.
   - **Likely infeasible: SR-1, SR-5 and SR-7** (24 records). Their funded ratios run from 1.25 to 5.55. In the single run, all 8 SR-4 records had ratios of 1.43 to 5.82, and Owl could fund only 38.65% to 85.03% of the need.
   - **Unknown: SR-2 and SR-3** (16 records). Their ratios run from 0.78 to 0.90. No single record had a ratio between 0.75 and 1.43. My one solve was blocked by the lock.
5. **State tax.** Only IV-5 and SR-5 draw states with an income tax (CA, NY, NJ, OR and MN; SR-5's 8 draws have no NJ).
   - None of the 10 drawn states has a pension exemption in Owl's `data/taxes_state.toml`. So the replay's refusal at `B/rules/replay_base.py:121` never trips.
   - NY has a $20,000 per-person retirement-income exemption from age 59.5. The replay reads it for person 0 only (`replay_base.py:265`). That is correct only when p1 owns every pre-tax dollar and every conversion.
   - MN taxes Social Security.
6. **Pilot: IV-1. Runner-up: IV-2.** Reasons are in section 5.

## 1. The 12 specs

Shared by all 12 (each `specs/<ID>_record_params.yaml`):

- `filing_status` is fixed to married.
- The spouse is 0 to 4 years younger: `spouse_birth_year = birth_year + _spouse_gap`, with the gap drawn from `uniform_int [0, 4]`. In the draws, the gap is 0 to 4 everywhere except SR-5, where it is 0 to 3.
- `planning_year = birth_year + 95`. So p1 is 95 in the last plan year and p2 is 91 to 95. Neither person dies in the record.
- `target_asset_mix` is drawn from `uniform_int [3, 6]`, so stocks are 40% to 70%.
- Contributions, match, profit share, `basis_balance` and `inherited_ira_balance` are all fixed at 0.
- `salary` is drawn but does not matter after retirement, except in one place: `mcc/project.py:185-189` uses salary as the IRMAA look-back MAGI for any year y with y - 2 <= `retirement_year`. Owl gets no `previousMAGIs` from the converter.

What the record means for a couple:

- Money is household totals, and p1 owns `balance_pre` (SKILL.md lines 58 and 64).
- Each person claims at `ss_age` in their own year: `floor(birth + ss_age)` (`mcc/project.py:95`).
- The household benefit splits by `spouse_salary_share` s, with p2 getting s and p1 getting 1 - s, but only when s > 0. Otherwise p1 gets everything (`project.py:91-94`).
- Benefits are scaled by p1's claim factor for both people (`project.py:90`).
- RMDs come from p1's pre-tax account only (`project.py:170`).
- n65 counts both people (`project.py:121`).
- The state tax is a flat rate on ordinary income plus qualified income (`mcc/tax.py:81`; rates in `mcc/rules.py:63-74`): TX, FL, NV, WA and TN pay 0%; CA 6%; NY 5.5%; NJ 5%; OR 8%; MN 6.5%.

| Spec | Claim, slot (label) | p1 born | ss_age | SS $k | expenses $k | health $k | pre-tax $M | Roth $k | taxable | HSA $k | states | constraints |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IV-1 | income_valley P1 (present, clear, difficulty 1) | 1964-66 | 70 (80%) / 69 | 55-100 | 75-120 | 10-24 | 1.2-2.2 | 0-150 | 5.5-8 years of spending | 0-30 | TX FL NV WA TN | pre-tax / (pre + taxable + Roth) >= 0.55; est TI 2026 <= 60,800; FR <= 0.75 |
| IV-2 | IV P2 (marginal) | 1962 | U[66, 68] | 45-80 | same as IV-1 | same | same | same | same | same | same | same |
| IV-3 | IV P3 (near miss: absent) | 1961 | U[66, 67] | 45-80 | same | same | same | same | same | same | same | same |
| IV-5 | IV P5 (high-tax state) | 1964-66 | 70 / 69 | 55-100 | same | same | same | same | same | same | CA NY NJ OR MN | same |
| IV-7 | IV P7 (with rmd_pressure) | 1964-66 | 70 / 69 | 55-100 | same | same | **1.6-2.2** | same | same | same | TX FL NV WA TN | same |
| SR-1 | shortfall_risk P1 (present) | 1960-64 | U[67, 70] | 40-70 | 90-140 | 12-20 | 0.5-1.2 | 0-100 | 0.5-2 years | 0-20 | TX FL NV WA TN | FR >= 1.10; valley <= 2 |
| SR-2 | SR P2 (marginal) | 1960-64 | U[67, 70] | 40-70 | 64-90 | 12-20 | 0.9-1.5 | 0-100 | 0.5-2 years | 0-20 | same | 0.85 <= FR <= 0.90; valley <= 2 |
| SR-3 | SR P3 (absent) | 1960-64 | U[67, 70] | 40-70 | 62-90 | 12-20 | 1.0-1.7 | 0-100 | 0.5-2 years | 0-20 | same | 0.78 <= FR <= 0.84; valley <= 2 |
| SR-5 | SR P5 (high-tax state) | 1960-64 | U[67, 70] | 40-70 | 90-140 | 12-20 | 0.5-1.2 | 0-100 | 0.5-2 years | 0-20 | CA NY NJ OR MN | FR >= 1.10; valley <= 2 |
| SR-7 | SR P7 (with ss_bridge) | 1963-65 | U[62, 64] | 36-60 | 90-140 | 12-20 | 0.5-1.2 | 0-100 | 0.5-2 years | 0-20 | TX FL NV WA TN | FR >= 1.10; valley <= 2; claim_year >= 2026 and > retirement_year; implied household PIA $3,500-8,000 a month |
| BR-7 | ss_bridge P7 (with income_valley) | 1965 | U[64, 65] | 42-72 | 65-100 | 10-18 | 1.2-2.0 | 0-100 | `_cover`[1, 1.5] x (70 - ss_age) x 0.6 x spending | 0-30 | TX FL NV WA TN | 8 constraints (section 3) |
| BU-4 | bracket_usage P4 (widowed, flipped to married) | 1956-59 | U[66.5, 67] | 70-84 | 150-165 | 12-15 | 1.2-1.7 | **900-1,500** | 0-0.5 years | 0-15 | TX FL NV WA TN | 6 constraints (section 3) |

`retirement_year` is drawn from 2024-2025 everywhere except BU-4, which draws 2018-2023. "Spending" in the taxable column means expenses plus health.

What each label expects (`specs/<ID>.md`, third block):

- **IV-1, IV-2, IV-5:** convert from 2026 to `taxable_exhausted_year`, $40k to $90k a year. Ride-alongs: rmd_pressure and tax_torpedo.
- **IV-7:** convert $60k to $120k a year, up to the top of the 22% bracket.
- **IV-3:** no opportunity.
- **SR-1, SR-2, SR-5:** reduce spending by $20k to $60k. **SR-7:** reduce by $15k to $50k and delay the claim to 70. **SR-3:** no opportunity.
- **BR-7:** delay the claim to 70, and bridge from pre-tax at $40k to $90k a year from 2026 to `birth_year + 70`.
- **BU-4:** cap pre-tax at the bracket boundary, $12k to $30k a year, from `taxable_exhausted_year` to `pretax_exhausted_year`.

## 2. How the single run drew its records, and the married draws

**The rule.** `catalog.draw_records(spec)` calls `benchmark.mccheck_lite.sampler.sample(spec_params(spec), 8, zlib.crc32(spec.encode()))` (`B/cases/catalog.py:54-58`). The manifest records it as `"seed_rule": "zlib.crc32(spec.encode())"` (`B/cases/run_cases.py:297`). The scope check draws 200 records with the same seed (`integrate/benchmark/ranges/retirees.py:64`). The sampler appends accepted draws in order from one `default_rng(seed)` stream (`mcc/sampler.py:477-490`), so the 8 records are the first 8 of those 200.

How the sampler works:

- Each attempt draws every helper and field, in dependency order (`sampler.py:440-465`).
- Year fields are rounded to integers (`sampler.py:458-459`).
- Any failed constraint redraws the whole record (`sampler.py:468-474`, `484-489`).
- `run_cases.case_list` draws all in-scope specs (`run_cases.py:48-52`) and keeps only `SINGLE_SPECS` (`run_cases.py:58`, `catalog.py:24`).

**Attempts to get 8 records:** BR-7 9, BU-4 24, IV-1 11, IV-2 10, IV-3 8, IV-5 9, IV-7 9, SR-1 8, SR-2 157, SR-3 77, SR-5 9, SR-7 10. The narrow funded-ratio bands of SR-2 and SR-3 cost the most redraws (`married_draws.json`, `specs.*.constraint_failures`).

**Per spec, over the 8 draws.** Ages are in 2026. "Claims in" counts years from 2026 to the claim year `floor(birth + ss_age)`. RMDs are p1's, at `birth + rmd_start_age` (`mcc/rules.py:153-160`); the sibling confirmed Owl's start year matches for IV-1_r3 (`probe_plan.json`). "Pre-tax share" is pre-tax over all four balances. "Need" is expenses plus health. s* is the smallest p2 share Owl pays without adding a spousal top-up (from the sibling's `probe_ss.json`). "s < s*" counts the draws where Owl would overpay p2 if each person got their own PIA.

| Spec | p1 / p2 age | p1 claims in | p2 claims in | gap > 0 | p1 RMD in | pre-tax share | need $k | SS $k | need / SS | FR | p2 SS share s | s < s* | states drawn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BR-7 | 61 / 57-61 | 3 | 3-7 | 4 of 8 | 14 | 0.71-0.83 | 81-111 | 44-69 | 1.25-1.98 | 0.31-0.70 | 0.06-0.40 | 5 | FL NV WA |
| BU-4 | 67-70 / 63-70 | claimed 1-4 years ago | (p2 gets $0) | 5 | 3-6 | 0.46-0.61 | 165-172 | 74-79 | 2.09-2.27 | 0.67-0.74 | 0 (fixed) | 8 | FL NV TN TX WA |
| IV-1 | 60-62 / 57-62 | 7-10 | 7-13 | 6 | 13-15 | 0.58-0.73 | 96-131 | 58-99 | 1.03-1.76 | 0.04-0.69 | 0.015-0.50 | 5 | FL NV TN TX WA |
| IV-2 | 64 / 60-64 | 2-3 | 3-6 | 7 | 11 | 0.62-0.70 | 94-133 | 59-77 | 1.35-1.94 | 0.27-0.65 | 0.03-0.44 | 3 | FL NV TN TX WA |
| IV-3 | 65 / 61-65 | 1 | 1-5 | 6 | 10 | 0.61-0.72 | 97-132 | 46-77 | 1.31-2.74 | 0.24-0.69 | 0.04-0.37 | 7 | FL NV TN TX WA |
| IV-5 | 60-62 / 56-62 | 7-10 | 8-14 | 7 | 13-15 | 0.60-0.76 | 98-128 | 58-94 | 1.20-1.77 | 0.24-0.65 | 0.015-0.49 | 5 | CA MN NJ NY OR |
| IV-7 | 60-62 / 56-61 | 8-10 | 9-13 | 7 | 13-15 | 0.64-0.72 | 95-129 | 61-100 | 1.03-2.14 | 0.05-0.72 | 0.04-0.45 | 6 | FL NV TX WA |
| SR-1 | 63-66 / 60-65 | 1-5 | 3-9 | 7 | 9-12 | 0.67-0.82 | 106-154 | 41-60 | 2.13-3.68 | **1.25-3.94** | 0.03-0.39 | 6 | FL NV TN TX WA |
| SR-2 | 62-66 / 59-65 | 2-6 | 3-9 | 7 | 9-13 | 0.83-0.95 | 82-100 | 41-67 | 1.31-2.19 | 0.85-0.90 | 0.15-0.48 | 5 | FL NV TX WA |
| SR-3 | 63-66 / 61-65 | 2-6 | 4-7 | 6 | 9-12 | 0.86-0.92 | 86-107 | 41-66 | 1.42-2.15 | 0.79-0.84 | 0.05-0.48 | 7 | FL NV TN TX WA |
| SR-5 | 62-66 / 59-66 | 3-6 | 3-8 | 5 | 9-13 | 0.74-0.90 | 109-150 | 42-69 | 1.62-3.53 | **1.78-5.55** | 0.01-0.48 | 5 | CA MN NY OR |
| SR-7 | 61-62 / 57-61 | 0-2 | 1-6 | 7 | 13-14 | 0.71-0.87 | 106-155 | 40-60 | 2.20-3.43 | **1.59-2.43** | 0.003-0.43 | 5 | FL TN TX WA |

More from the same draws (`married_draws.json`, `derived`):

- **Wealth.**
  - IV and BR-7: $1.6M to $3.1M; taxable $313k to $988k.
  - SR: $0.7M to $1.8M; taxable $45k to $260k, which is 0.5 to 2 years of spending.
  - BU-4: $2.6M to $3.0M, with Roth of $1.0M to $1.36M and taxable of $2k to $83k.
- **The order of events.** In every spec p2 claims before p1's RMDs start (0 of 96 draws otherwise).
- **When Social Security turns on, and the valley.**
  - In IV-1, IV-5 and IV-7, p1 claims in 2033 to 2036. The record's taxable account runs out in 2032 to 2036 (`taxable_exhausted_year`), so the valley ends at the claims.
  - In IV-2 and IV-3, Social Security starts in years 1 to 6. The screen's taxable account then never runs out: `taxable_exhausted_year` is `planning_year + 1` (2057-2058).
- **Years before 65.** Owl charges no Medicare premium before 65, so these are the years with the gap the sibling describes (`owl_married.md`, Bottom line 5). By person, p1 / p2:
  - IV-1, IV-5, IV-7: 3-5 / 3-9;
  - BR-7, SR-7: 3-4 / 4-8;
  - IV-2: 1 / 1-5;
  - IV-3: 0 / 0-4;
  - SR-1, SR-2, SR-3, SR-5: 0-3 / 0-6;
  - BU-4: 0 / 0-2.
- **Estimated taxable income in 2026** (the screen): IV $7k to $27k; BR-7 $0 to $11k; SR $0 to $64k; BU-4 $30k to $124k.
- **The spousal top-up.** s < s* in 67 of the 96 draws, the same count as the sibling's. BU-4 is 8 of 8, because s is fixed at 0.

**State tax in Owl** (MFJ entries from `owl/tax_state.get_state_entry`, probed in memory):

- TX, FL, NV, WA and TN have no income tax: no brackets, an unlimited retirement exemption, and Social Security untaxed.
- **CA:** standard deduction $11,080, plus a per-filer personal credit and a 65+ credit.
- **NY:** $16,050, plus a retirement-income exemption of $20,000 per person from age 59.5.
- **NJ:** a $1,000 personal exemption and a $1,000 65+ exemption per filer. The toml gives NJ no pension exclusion.
- **OR:** $5,820, plus a per-filer credit.
- **MN:** $30,600; MN is the only one that taxes Social Security.
- `pension_exemption` is 0 in all ten states, and all ten treat conversions as `exemption`.
- Owl applies the exemption cap per person, and one spouse cannot use the other's unused cap (`owl/tax_state.py:332-345`).
- The record instead taxes ordinary and qualified income at a flat rate with no exemption (`mcc/tax.py:81`). For IV-5 and SR-5 that is a record-vs-Owl gap, not a replay refusal.

## 3. What the single converter would refuse besides "married"; BR-7 and BU-4

`convert.check_record` (`B/cases/convert.py:98-129`) refuses, apart from married (lines 103-104):

- a data gap (100-102);
- still working in 2026 (107-108);
- contributions (109-111);
- an inherited IRA (112-113);
- basis in the pre-tax account (114-115);
- a claim age outside 62 to 70 (116-117);
- an asset mix outside 2 to 7 (118-119);
- an unknown state (120-123);
- a past planning year (124-125);
- negative money (126-129).

**None of the 96 married records hits any of these** (`married_draws.json`, `other_converter_refusals` is empty for every record):

- Latest `retirement_year`: 2025 (BU-4: 2023). Nobody works in 2026.
- Every contribution field is fixed at 0, as are `basis_balance` and `inherited_ira_balance`, and both original-owner fields are null.
- `ss_age` runs from 62.10 (SR-7_r5) to 70.
- The mix is 3 to 6, and every state is known to Owl.

Things the converter would not refuse, but that a married converter must decide:

- the PIA split and the spousal top-up (67 of 96 draws, `owl_married.md` section 6);
- two Medicare starts and the gap before 65 (above);
- the per-person conversion cap. Owl caps each person at `maxRothConversion` (`owl/plan.py:3409-3418`). With every account on p1, the household cap is the fixture's $100k (`convert.py:64`). The sibling's IV-1_r3 solve hit that cap in 21 of 34 years.
- the IRMAA look-back on salary in the record's own simulator (`mcc/project.py:185-189`). It only matters for people 65 or older in 2026 or 2027 whose year y - 2 was a working year: IV-3's p1, IV-2's p1 in 2027 if retired in 2025, and SR draws born in 1960 or 1961.

**BR-7 (ss_bridge, slot P7, a composite with IV).** Source: `specs/BR-7_record_params.yaml` and `specs/BR-7.md`.

- **The household.**
  - p1 is born in 1965 (61 in 2026) and retired in 2024 or 2025.
  - The household claims early, at 64.0 to 65.0. In the draws (64.24 to 64.99) p1 claims in 2029 and p2 in 2029 to 2033.
  - The taxable account is sized to bridge: `_cover` (1.0 to 1.5) x (70 - ss_age) x 0.6 x spending. That gives $313k to $531k, or 3.1 to 5.2 years of runway.
  - Pre-tax is $1.2M to $1.95M (a 0.71 to 0.83 share of wealth).
- **Its 8 constraints** (lines 40-47):
  - `claim_year() >= 2026` and `> retirement_year`;
  - implied household PIA of $3,500 to $8,000 a month;
  - FR <= 0.75 (0.31 to 0.70 drawn);
  - `valley_years() >= 3` (exactly 3.0 in all 8 draws: 2026 to 2028);
  - estimated taxable income in 2026 <= 60,800;
  - pre-tax share >= 0.55.
- **The label** (BR-7.md):
  - Two primaries: ss_bridge (delay the claim to 70) and income_valley (bridge from pre-tax at $40k to $90k a year, 2026 to 2035).
  - rmd_pressure fires in 100% of the light checker's draws and tax_torpedo in 76%.
- **For a replay.**
  - The claim age is an input. The single converter passes no `withSSAges` (`convert.py:202`), and the adapter sets `withSSAges` to None on paths (`adapter/core.py:337, 340`). I did not confirm Owl's own default.
  - So the label's main move, delaying the claim, is not tested. A replay would test the 3-year bridge and the conversions.
  - In 5 of 8 draws s < s* (s* = 0.333 at a 64-65 claim).

**BU-4 (bracket_usage, slot P4, the widowed persona flipped to married).**

- **How it was made.** `diff specs/BU-1_record_params.yaml specs/BU-4_record_params.yaml` shows the spouse lines were added, filing became married, and money was scaled up: SS $40-48k to $70-84k, expenses $82-90k to $150-165k, health $7-9k to $12-15k, pre-tax $0.65-0.95M to $1.2-1.7M, Roth $0.5-0.85M to $0.9-1.5M. The thresholds were rescaled to MFJ.
- **It keeps two widowed traits:**
  - `spouse_salary_share` is fixed at 0, so the record pays the whole household benefit to p1 (`project.py:91-94`), and p2 gets $0 from p2's own claim year.
  - Long retirement: retired 2018 to 2023, with p1 67 to 70. Every p1 claimed in 2022 to 2025, before the plan starts.
- **The household.**
  - Taxable is nearly empty: 0 to 0.5 years of spending ($2k to $83k).
  - The need is $165k to $172k against $74k to $79k of Social Security. That leaves $87k to $96k a year from pre-tax and Roth.
  - p1's RMDs start in 2029 to 2032.
- **Its 6 constraints** (lines 40-45):
  - 2027 taxable income $15k to $30k above $100,800, so in the 22% bracket;
  - MAGI 2027 <= $208k, under IRMAA tier 1;
  - Social Security fully taxable at 85%;
  - pre-tax exhausted at least 5 years before the end (screen: 2042 to 2046);
  - FR <= 0.75 (0.67 to 0.74 drawn).
- **The label:** cap pre-tax at the bracket boundary, $12k to $30k a year.
- **For a replay.** BU-4 tests the income cap and early RMDs hard. It does not test claim timing; the conversions are unknown for the married flip. In its single twin BU-1, conversions were small or absent (`B/cases/convert_report.md`, "What Owl did", BU bullets). All 8 draws need the spousal top-up workaround, and Owl's survivor and spousal rules do not fit a household whose benefit is all p1's.

## 4. The two-person vcases

All seven are built from the demo fixture `job_loss_at_58_owl` (`integrate/src/analyst_agent/fixtures.py:58-101`): retired, maxBequest with `netSpending`, flat spending profile, heirs' rate 30%. Six use `ALLOC2`, a 60/40 to 40/60 glide for each person (`V:36-37`). `couple_doc` writes the same glide out in full (`perf/capabilities/common.py:58-62`). Numbers come from building each plan in memory with no solve (`vcases_couples.json`, plan year 0 = 2026). They match the sibling's table in `replay_single_assumptions.md` section 4.

| case (source) | ages 2026 | LE | horizons | first death (last year) | survivor phase | taxable / pre-tax / Roth by person, $k | PIA $/mo, claim ages | SS paid from | need $k, xmax $k | would be refused for |
|---|---|---|---|---|---|---|---|---|---|---|
| `couple_doc` (`common.py:38-67`) | 58, 60 | 92, 88 | 35, 29 | Sam, 2054 | 6 years | 150/900/130; 80/600/60 | 2600, 2200 at 67, 67 | 2035, 2033 | 90, 100 | two people; first death; per-person accounts; Alex under 59.5 in year 0 (`n595 = [1, 0]`) |
| `tests_couple` (`V:57-67`) | 62, 66 | 92, 88 | 31, 23 | Sam, 2048 | 8 | the same | the same | 2031, 2027 | 90, 100 | two people; death; per-person accounts |
| `couple50` (`V:195`) | 62, 66 | 111, 103 | 50, 38 | Sam, 2063 | 12 | the same | the same | 2031, 2027 | 90, 100 | the same |
| `big_ira_couple` (`V:81-91`) | 72, 71 | 89, 93 | 18, 23 | Lee, 2043 | 5 | 300/3000/100; 100/2000/50 | 3200, 2800 at 70, 70 | already paid | 180, 200 (per person) | the same |
| `modest_couple` (`V:105-115`) | 69, 70 | 91, 88 | 23, 19 | Chris, 2044 | 4 | 50/350/20; 30/250/20 | 1500, 2000 at 67, 67 | already paid | 62, 50 | the same |
| `age_gap_couple` (`V:143-153`) | 74, 54 | 86, 93 | 13, 40 | Chris, 2038 | **27** | 100/500/20; 50/250/40 | 2600, 1400 at 70, 67 | 2026, 2039 | 79, 100 | the same, plus Jamie under 59.5 to year 6 (`n595 = [0, 6]`; the replay's penalty reads p1's only, `replay_base.py:144`, `252`) |
| `pension_couple` (`V:156-168`) | 66, 63 | 87, 91 | 22, 29 | Pat, 2047 | 7 | 40/250/10; 20/150/10 | 1700, 1300 at 67, 67 | 2027, 2030 | 54, 50 | the same, plus **a pension** ($1,500 a month, not indexed): refused at `replay_base.py:95-96` (`piBar_in`) |

Notes on the table:

- **Pensions.** `piBar_in` is filled only when Owl adjusts its parameters at solve time (`owl/plan.py:2851`). So my build-only check, which reads the plan before any solve, cannot see the pension. The refusal follows from `pension_monthly_amounts = [1500, 0]` and was not run.
- **What all seven share:**
  - every one is in MN, which taxes Social Security, and none has a pension exemption (`state_pension_exemption` is False);
  - none holds an HSA;
  - none has ACA, contributions or a timeseries;
  - `chi` = 0.6, so spending drops to 60% for the survivor, and `eta` = 0.5;
  - each has a first death inside the plan, so the death machinery the sibling describes is needed;
  - each person holds pre-tax, so there are two RMD rows. RMDs start in 2043/2041 (couple_doc), 2039/2035 (tests_couple, couple50), 2027/2028, 2030/2029, 2026/2047 and 2035/2038.
- **Survivor benefits.** In `big_ira_couple`, `modest_couple` and `pension_couple`, the survivor's Social Security steps up to the larger benefit after the death (`zeta_year_after_death`). In `age_gap_couple`, Jamie's first payment comes in 2039, the year after Chris dies.
- **Born on the 1st.** Sam (1 August) and Dana (1 April) are born on the 1st of a month, so Owl's born-on-the-1st age rule applies to them (`owl/socialsecurity.py:92-100`).

So the vcases couples test death, the survivor phase and per-person accounts. The benchmark specs test none of these, because they have no death and p1 holds everything under the sibling's M1 mapping. Neither set alone covers a married replay.

## 5. Pilot recommendation

**Pilot: IV-1** (income_valley, P1, newly_retired_couple; draws IV-1_r0 to r7).

- **It is representative.**
  - It is the persona of 11 of the 12 specs.
  - IV-5 and IV-7 are IV-1 with a different state list or a higher pre-tax floor. The ages, claim ages and SS range are the same (see the diffs in section 1). So the pilot's machinery carries straight to 3 specs and to IV-2 and IV-3 in shape.
  - It draws the no-income-tax states that 9 of the 12 specs use. That separates married mechanics from state tax.
  - It is the married twin of IV-4, which the single run already ran: all 8 records solved and all 8 convert (`convert_report.md`). This gives a like-for-like single-vs-married comparison of the replay.
- **It is feasible at its need.**
  - FR runs from 0.04 to 0.69, inside the 0 to 0.75 band where all 40 single records solved.
  - IV-1_r3 (FR 0.04) solved at its need in 1.02 s under the M1 mapping (`probe_plan.json`).
  - Not confirmed: the hardest draw, IV-1_r2 (FR 0.69), was not solved because the lock was held.
- **It exercises all four mechanisms.**
  - **Conversions.** IV-1_r3 converts $2.67M over 32 years and hits the $100k cap 21 times (`probe_plan.json`). Pre-tax is a 0.58 to 0.73 share of wealth.
  - **The income cap.** The valley lasts 7 to 10 years (2026 to 2032-2036). Conversions and pre-tax withdrawals then meet Social Security, and later the RMDs. Estimated 2026 taxable income is $9k to $27k, so there is room to fill.
  - **RMDs.** p1's start in 2039 to 2041 (plan years 13 to 15) and run for about 20 years.
  - **Social Security for both.**
    - p1 claims in years 7 to 10 and p2 in years 7 to 13. Their claim years differ in 6 of 8 draws, including 3 draws (r1, r4, r5) with 3 to 4 years of p1 claimed and p2 not.
    - 5 of 8 draws (r0, r2, r3, r4, r7) have s < s*, and 3 do not. So both SS mappings get tested.
    - Medicare starts differ by person in 6 of 8 draws, with 3 to 8 years before 65.
  - **HSA.** $1.7k to $27k.
- **Weak points to know about.**
  - Claim ages are only 69 or 70, so Social Security turns on late (year 7 or later).
  - The $100k conversion cap is the fixture's value and is per person in Owl. With every account on p1, a couple with 1/0.6 times the single's money will sit at the cap more often than IV-4 did, so conversion results depend on that choice. The single IV-4 already hit the cap in year 1 in 5 of 8 records.

**Runner-up: IV-2** (IV P2; p1 born 1962).

- It covers IV-1's weak point. p1 claims at 66.3 to 67.2 in 2028 to 2029 (years 2 to 3) and p2 in years 3 to 6. So Social Security turns on during the conversion window, and RMDs come sooner (2037, year 11).
- It is likely feasible: FR 0.27 to 0.65.
- No-tax states; claim years differ in 7 of 8 draws; 3 of 8 draws have s < s*.
- Weaker than IV-1 because the birth year is fixed, the label is only "marginal", and there is no single twin.

Considered and not chosen:

- **BR-7.** A close third. Social Security starts at year 3, and taxable money funds the bridge. But it is a P7 composite with 8 constraints and a fixed birth year, and its label's main move (delay to 70) is not something a replay with fixed claim ages tests.
- **BU-4.** Not representative. Everyone has already claimed, p2's benefit is $0 by construction, so all 8 draws need the spousal workaround. Taxable is near zero and the need is $165k or more. It is a good later test of the income cap and early RMDs.
- **SR-1, SR-5, SR-7.** Likely infeasible at the need.
- **SR-2, SR-3.** Feasibility unknown. Pre-tax is 0.83 to 0.95 of wealth and taxable only 0.5 to 2 years of spending.
- **IV-5.** Adds state tax: NY's per-person exemption read at index 0, MN taxing Social Security, and per-filer credits. Better as the second step after IV-1.
- **IV-3.** Claims in year 1, so almost no time before Social Security; the label is a near miss.

## Not confirmed

- Owl feasibility at the need of any married record other than IV-1_r3. In particular IV-1_r2 (FR 0.69) and all of SR-2 and SR-3: `probe_sr2.py` is ready but was not run because `perf/cpu.lock` was held.
- Owl's default for `withSSAges` when the case leaves it out.
- That a pension in `pension_couple` reaches `piBar_in` and trips `replay_base.py:95-96`. That would need a solve; the build alone leaves `piBar_in` at 0.
- The married twins' conversion behaviour in Owl (IV-1 apart from r3, and BU-4).

## Correction (design review, 2026-12-07)

Owl's default for `withSSAges` is now confirmed: "fixed" (`owl/plan.py:4118`, `4123-4124`, `5633`). The adapter drops None-valued options before a solve (`adapter/core.py:159-162`), so the `withSSAges: None` it passes on paths (`337`, `340`) is removed, and claim ages stay at the case values in the plan and on paths. Also: BU-4 has gap years (p1 claimed, p2 not) in 4 of 8 draws (r1, r2, r4, r5), not all 8.
